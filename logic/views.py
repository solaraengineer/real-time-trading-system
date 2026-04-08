import csv
import json
import random
import string
import time
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from logic.decorators import jwt_required
from logic.models import Asset, Transaction, Wallet
from logic.redis_client import VALID_COINS, get_latest_price, verify_price_at_timestamp

QUOTE_EXPIRY_MS = 6000


def generate_transaction_id():
    chars = string.ascii_uppercase + string.digits
    return '#' + ''.join(random.choices(chars, k=31))


@require_POST
@csrf_protect
@jwt_required
def buy(request):
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    coin = body.get('coin', '').lower()
    if coin not in VALID_COINS:
        return JsonResponse({'error': 'Invalid coin. Must be btc, eth, or sol'}, status=400)

    try:
        amount = Decimal(str(body.get('amount', '')))
        client_price = Decimal(str(body.get('price', '')))
        client_timestamp = int(body.get('timestamp', 0))
        quoted_at = int(body.get('quoted_at', 0))
    except (InvalidOperation, ValueError, TypeError):
        return JsonResponse({'error': 'Invalid amount, price, or timestamp'}, status=400)

    if amount <= 0:
        return JsonResponse({'error': 'Amount must be positive'}, status=400)

    server_now_ms = int(time.time() * 1000)

    # Use quoted_at (client wall-clock) for expiry check, fall back to Binance timestamp
    expiry_ref = quoted_at if quoted_at > 0 else client_timestamp

    if expiry_ref > server_now_ms:
        return JsonResponse({'error': 'Invalid timestamp'}, status=400)

    if (server_now_ms - expiry_ref) > QUOTE_EXPIRY_MS:
        return JsonResponse({'error': 'Quote expired, re-quote at current price'}, status=400)

    # Use Binance timestamp for price verification (matches stored price history)
    verified_price = verify_price_at_timestamp(coin, client_price, client_timestamp)
    if verified_price is None:
        return JsonResponse({'error': 'Price data unavailable or price mismatch'}, status=400)

    with transaction.atomic():
        wallet = Wallet.objects.select_for_update().get(user=request.jwt_user)
        total = amount * verified_price

        if wallet.usd_balance < total:
            return JsonResponse({'error': 'Insufficient funds'}, status=400)

        wallet.usd_balance -= total
        wallet.save()

        asset, created = Asset.objects.select_for_update().get_or_create(
            user=request.jwt_user,
            asset_name=coin,
            defaults={'amount': Decimal('0'), 'price': verified_price, 'wallet': wallet},
        )
        asset.amount += amount
        asset.price = verified_price
        asset.save()

        tx = Transaction.objects.create(
            user=request.jwt_user,
            transaction_id=generate_transaction_id(),
            wallet=wallet,
            coin=coin,
            type='buy',
            amount=amount,
            price=verified_price,
            total=total,
        )

    return JsonResponse({
        'status': 'ok',
        'transaction_id': tx.transaction_id,
        'coin': coin,
        'amount': str(amount),
        'price': str(verified_price),
        'total': str(total),
        'balance': str(wallet.usd_balance),
    })


@require_POST
@csrf_protect
@jwt_required
def sell(request):
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    coin = body.get('coin', '').lower()
    if coin not in VALID_COINS:
        return JsonResponse({'error': 'Invalid coin. Must be btc, eth, or sol'}, status=400)

    try:
        amount = Decimal(str(body.get('amount', '')))
    except (InvalidOperation, ValueError, TypeError):
        return JsonResponse({'error': 'Invalid amount'}, status=400)

    if amount <= 0:
        return JsonResponse({'error': 'Amount must be positive'}, status=400)

    price_data = get_latest_price(coin)
    if price_data is None:
        return JsonResponse({'error': 'Price data unavailable'}, status=400)
    price, _ = price_data

    with transaction.atomic():
        try:
            asset = Asset.objects.select_for_update().get(
                user=request.jwt_user, asset_name=coin
            )
        except Asset.DoesNotExist:
            return JsonResponse({'error': 'No holdings for this coin'}, status=400)

        if asset.amount < amount:
            return JsonResponse({'error': 'Insufficient holdings'}, status=400)

        asset.amount -= amount
        asset.save()

        total = amount * price

        wallet = Wallet.objects.select_for_update().get(user=request.jwt_user)
        wallet.usd_balance += total
        wallet.save()

        tx = Transaction.objects.create(
            user=request.jwt_user,
            transaction_id=generate_transaction_id(),
            wallet=wallet,
            coin=coin,
            type='sell',
            amount=amount,
            price=price,
            total=total,
        )

    return JsonResponse({
        'status': 'ok',
        'transaction_id': tx.transaction_id,
        'coin': coin,
        'amount': str(amount),
        'price': str(price),
        'total': str(total),
        'balance': str(wallet.usd_balance),
    })


@require_GET
@jwt_required
def wallet_info(request):
    wallet = Wallet.objects.get(user=request.jwt_user)
    return JsonResponse({
        'usd_balance': str(wallet.usd_balance),
        'wallet_name': wallet.wallet_name,
        'wallet_hash': wallet.wallet_hash,
    })


@require_GET
@jwt_required
def assets_list(request):
    assets = Asset.objects.filter(user=request.jwt_user, amount__gt=0)
    return JsonResponse({
        'assets': [
            {
                'asset_name': a.asset_name,
                'amount': str(a.amount),
                'price': str(a.price),
            }
            for a in assets
        ]
    })


@require_GET
@jwt_required
def transactions_list(request):
    limit = min(int(request.GET.get('limit', 50)), 200)
    offset = int(request.GET.get('offset', 0))
    txs = Transaction.objects.filter(user=request.jwt_user).order_by('-created_at')[offset:offset + limit]
    return JsonResponse({
        'transactions': [
            {
                'id': tx.id,
                'transaction_id': tx.transaction_id,
                'coin': tx.coin,
                'type': tx.type,
                'amount': str(tx.amount),
                'price': str(tx.price),
                'total': str(tx.total),
                'created_at': tx.created_at.isoformat(),
            }
            for tx in txs
        ]
    })


@require_GET
@jwt_required
def portfolio(request):
    wallet = Wallet.objects.get(user=request.jwt_user)
    assets = Asset.objects.filter(user=request.jwt_user, amount__gt=0)
    holdings = []
    crypto_total = Decimal('0')
    for a in assets:
        price_data = get_latest_price(a.asset_name)
        current_price = price_data[0] if price_data else a.price
        value = a.amount * current_price
        crypto_total += value
        holdings.append({
            'coin': a.asset_name,
            'amount': str(a.amount),
            'price': str(current_price),
            'value': str(value),
        })
    total_value = wallet.usd_balance + crypto_total
    return JsonResponse({
        'usd_balance': str(wallet.usd_balance),
        'total_value': str(total_value),
        'holdings': holdings,
    })


@require_GET
@jwt_required
def transactions_export(request):
    txs = Transaction.objects.filter(user=request.jwt_user).order_by('-created_at')
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="cryptical_transactions.csv"'
    writer = csv.writer(response)
    writer.writerow(['Transaction ID', 'Date', 'Type', 'Coin', 'Amount', 'Price (USD)', 'Total (USD)'])
    for tx in txs:
        writer.writerow([
            tx.transaction_id,
            tx.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            tx.type.upper(),
            tx.coin.upper(),
            str(tx.amount),
            str(tx.price),
            str(tx.total),
        ])
    return response


@require_GET
@jwt_required
def transaction_detail(request, tx_id):
    try:
        tx = Transaction.objects.select_related('wallet').get(id=tx_id, user=request.jwt_user)
    except Transaction.DoesNotExist:
        return JsonResponse({'error': 'Transaction not found'}, status=404)
    return JsonResponse({
        'id': tx.id,
        'transaction_id': tx.transaction_id,
        'coin': tx.coin,
        'type': tx.type,
        'amount': str(tx.amount),
        'price': str(tx.price),
        'total': str(tx.total),
        'created_at': tx.created_at.isoformat(),
        'wallet_hash': tx.wallet.wallet_hash,
        'username': request.jwt_user.username,
    })
