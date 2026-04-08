import functools

import jwt
from django.conf import settings
from django.http import JsonResponse
from logic.models import User


def jwt_required(view_func):
    @functools.wraps(view_func)
    def wrapper(request, *args, **kwargs):
        token = request.COOKIES.get('jwt_token')
        if not token:
            return JsonResponse({'error': 'Authentication required'}, status=401)
        try:
            payload = jwt.decode(token, settings.JWT_SECRET, algorithms=['HS256'])
        except jwt.ExpiredSignatureError:
            return JsonResponse({'error': 'Token expired'}, status=401)
        except jwt.InvalidTokenError:
            return JsonResponse({'error': 'Invalid token'}, status=401)
        try:
            request.jwt_user = User.objects.get(id=payload['user_id'])
        except User.DoesNotExist:
            return JsonResponse({'error': 'User not found'}, status=401)
        return view_func(request, *args, **kwargs)
    return wrapper
