import json
import os
from decimal import Decimal

import redis

VALID_COINS = ('btc', 'eth', 'sol')
PRICE_TTL_MS = 15000

_pool = None


def _get_pool():
    global _pool
    if _pool is None:
        url = os.environ.get('REDIS_URL', '127.0.0.1:6379')
        if not url.startswith(('redis://', 'rediss://', 'unix://')):
            url = f'redis://{url}'
        _pool = redis.ConnectionPool.from_url(url)
    return _pool


def get_redis():
    return redis.Redis(connection_pool=_get_pool())


def store_price(coin: str, price: float, timestamp: int):
    r = get_redis()
    pipe = r.pipeline()
    pipe.set(f'price:{coin}', json.dumps({'price': price, 'timestamp': timestamp}))
    pipe.zadd(f'prices:{coin}', {str(price): timestamp})
    cutoff = timestamp - PRICE_TTL_MS
    pipe.zremrangebyscore(f'prices:{coin}', '-inf', f'({cutoff}')
    pipe.execute()


def get_latest_price(coin: str):
    r = get_redis()
    data = r.get(f'price:{coin}')
    if data is None:
        return None
    parsed = json.loads(data)
    return Decimal(str(parsed['price'])), parsed['timestamp']


def verify_price_at_timestamp(coin: str, client_price: Decimal, client_timestamp: int):
    r = get_redis()
    low = client_timestamp - 5000
    high = client_timestamp + 5000
    entries = r.zrangebyscore(f'prices:{coin}', low, high)
    if not entries:
        latest = r.get(f'price:{coin}')
        if latest is None:
            return None
        import json as _json
        data = _json.loads(latest)
        stored_price = Decimal(str(data['price']))
        tolerance = max(Decimal('0.01'), stored_price * Decimal('0.001'))
        if abs(stored_price - client_price) <= tolerance:
            return stored_price
        return None
    for entry in entries:
        stored_price = Decimal(entry.decode())
        tolerance = max(Decimal('0.01'), stored_price * Decimal('0.001'))
        if abs(stored_price - client_price) <= tolerance:
            return stored_price
    return None
