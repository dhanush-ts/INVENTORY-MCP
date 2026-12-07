import hashlib
from datetime import timedelta

import jwt
from django.conf import settings
from django.utils import timezone

from user_manager.models import *
from utils.types import *

JWT_ALGORITHM = "HS256"


def password_fingerprint(user) -> str:
    """Short fingerprint of the stored password hash. It is embedded in every token,
    so changing the password instantly invalidates all tokens issued before."""
    return hashlib.sha256(user.password.encode()).hexdigest()[:16]


class AuthHelper:

    @staticmethod
    def generate_token(user, user_type):
        now = timezone.now()
        payload = {
            'id': user.id,
            'user_type': user_type,
            'pv': password_fingerprint(user),
            'iat': now,
            'exp': now + timedelta(hours=settings.JWT_ACCESS_TTL_HOURS),
        }
        return jwt.encode(payload, settings.JWT_ACCESS_SECRET, algorithm=JWT_ALGORITHM)

    @staticmethod
    def decode_token(token):
        # algorithms is pinned to a list: "none" and RS/HS confusion are rejected,
        # and exp/iat must be present (a token without expiry is never accepted).
        return jwt.decode(
            token,
            settings.JWT_ACCESS_SECRET,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "iat", "id", "user_type"]},
        )

    @staticmethod
    def get_user(mobile_no):
        try:
            user = Owner.objects.get(mobile_number=mobile_no)
            user_type = UserType.OWNER
        except Owner.DoesNotExist:
            user = Employee.objects.get(mobile_number=mobile_no)
            user_type = UserType.EMPLOYEE
        except Exception:
            raise Exception("User not Found")
        return (user, user_type)

    @staticmethod
    def request_method_to_permission_type(request_method):
        if request_method == 'GET':
            return PermissionType.READ
        elif request_method == 'POST':
            return PermissionType.CREATE
        elif request_method == 'DELETE':
            return PermissionType.DELETE
        else:
            return PermissionType.UPDATE
