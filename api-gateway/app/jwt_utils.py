"""
JWT utility functions for the API Gateway.
"""
import jwt
import datetime
from django.conf import settings


def generate_tokens(user_data, role):
    """Generate JWT access and refresh tokens."""
    now = datetime.datetime.utcnow()

    access_payload = {
        'user_id': user_data.get('id'),
        'email': user_data.get('email'),
        'name': user_data.get('name'),
        'role': role,  # ADMIN, STAFF, CUSTOMER
        'type': 'access',
        'iat': now,
        'exp': now + settings.JWT_ACCESS_TOKEN_LIFETIME,
    }

    refresh_payload = {
        'user_id': user_data.get('id'),
        'email': user_data.get('email'),
        'role': role,
        'type': 'refresh',
        'iat': now,
        'exp': now + settings.JWT_REFRESH_TOKEN_LIFETIME,
    }

    access_token = jwt.encode(access_payload, settings.JWT_SECRET_KEY, algorithm='HS256')
    refresh_token = jwt.encode(refresh_payload, settings.JWT_SECRET_KEY, algorithm='HS256')

    return {
        'access_token': access_token,
        'refresh_token': refresh_token,
        'token_type': 'Bearer',
        'expires_in': int(settings.JWT_ACCESS_TOKEN_LIFETIME.total_seconds()),
    }


def verify_token(token):
    """Verify and decode a JWT token."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_user_from_request(request):
    """Extract user info from JWT token in request header."""
    auth_header = request.META.get('HTTP_AUTHORIZATION', '')
    if not auth_header.startswith('Bearer '):
        return None

    token = auth_header[7:]
    return verify_token(token)


# RBAC permission constants
ROLE_ADMIN = 'ADMIN'
ROLE_STAFF = 'STAFF'
ROLE_SENIOR_STAFF = 'SENIOR_STAFF'
ROLE_CUSTOMER = 'CUSTOMER'

# Permission map
PERMISSIONS = {
    ROLE_ADMIN: ['*'],  # Full access
    ROLE_SENIOR_STAFF: ['manage_products', 'manage_orders', 'manage_shipping', 'view_customers', 'manage_staff'],
    ROLE_STAFF: ['manage_products', 'manage_orders', 'manage_shipping', 'view_customers'],
    ROLE_CUSTOMER: ['view_products', 'manage_cart', 'create_order', 'view_own_orders', 'write_review'],
}


def has_permission(role, permission):
    """Check if a role has a specific permission."""
    if role == ROLE_ADMIN:
        return True
    return permission in PERMISSIONS.get(role, [])


def require_roles(*allowed_roles):
    """Decorator-style check for allowed roles."""
    def check(user):
        if not user:
            return False
        return user.get('role') in allowed_roles
    return check
