import secrets
from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.contrib.auth import authenticate
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from logic.models import User, Wallet


def _issue_jwt(user):
    payload = {
        'user_id': user.id,
        'exp': datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRY_HOURS),
        'iat': datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm='HS256')


@require_http_methods(['GET', 'POST'])
def login_view(request):
    if request.method == 'GET':
        return render(request, 'login.html')

    username = request.POST.get('username', '').strip()
    password = request.POST.get('password', '')

    if not username or not password:
        return render(request, 'login.html', {'error': 'All fields are required'})

    user = authenticate(request, username=username, password=password)
    if user is None:
        return render(request, 'login.html', {'error': 'Invalid credentials'})

    token = _issue_jwt(user)
    response = HttpResponseRedirect('/')
    response.set_cookie('jwt_token', token, httponly=True, samesite='Lax', max_age=settings.JWT_EXPIRY_HOURS * 3600)
    return response


@require_http_methods(['GET', 'POST'])
def register_view(request):
    if request.method == 'GET':
        return render(request, 'register.html')

    username = request.POST.get('username', '').strip()
    email = request.POST.get('email', '').strip()
    password = request.POST.get('password', '')
    confirm_password = request.POST.get('confirm_password', '')

    if not all([username, email, password, confirm_password]):
        return render(request, 'register.html', {'error': 'All fields are required'})

    if password != confirm_password:
        return render(request, 'register.html', {'error': 'Passwords do not match'})

    if len(password) < 8:
        return render(request, 'register.html', {'error': 'Password must be at least 8 characters'})

    if User.objects.filter(username=username).exists():
        return render(request, 'register.html', {'error': 'Username already taken'})

    if User.objects.filter(email=email).exists():
        return render(request, 'register.html', {'error': 'Email already in use'})

    user = User.objects.create_user(username=username, email=email, password=password)

    Wallet.objects.create(
        user=user,
        wallet_name=f"{username}'s Wallet",
        wallet_hash=secrets.token_hex(16),
        usd_balance=10000.00,
    )

    token = _issue_jwt(user)
    response = HttpResponseRedirect('/')
    response.set_cookie('jwt_token', token, httponly=True, samesite='Lax', max_age=settings.JWT_EXPIRY_HOURS * 3600)
    return response


def logout_view(request):
    response = HttpResponseRedirect('/login/')
    response.delete_cookie('jwt_token')
    return response


def dashboard_view(request):
    token = request.COOKIES.get('jwt_token')
    if not token:
        return HttpResponseRedirect('/login/')
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=['HS256'])
        user = User.objects.get(id=payload['user_id'])
    except (jwt.InvalidTokenError, User.DoesNotExist):
        return HttpResponseRedirect('/login/')
    return render(request, 'index.html', {'user': user})
