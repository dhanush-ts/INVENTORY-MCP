import hmac

import jwt
from rest_framework import authentication, exceptions, permissions

from user_manager.models import *
from utils.helper import Helper
from utils.types import *

from .helper import AuthHelper, password_fingerprint


class IsAuthenticated(authentication.BaseAuthentication):
    """Bearer-JWT authentication for owners and employees."""

    def authenticate_header(self, request):
        return 'Bearer realm="api"'

    def authenticate(self, request):
        header = request.META.get('HTTP_AUTHORIZATION', '')
        parts = header.split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            raise exceptions.AuthenticationFailed('Authentication credentials were not provided.')
        try:
            payload = AuthHelper.decode_token(parts[1])
        except jwt.ExpiredSignatureError:
            raise exceptions.AuthenticationFailed('Token expired, sign in again.')
        except jwt.PyJWTError:
            raise exceptions.AuthenticationFailed('Invalid token.')

        user_type = payload.get('user_type')
        try:
            if user_type == UserType.EMPLOYEE:
                user = Employee.objects.select_related('role', 'branch').get(id=payload['id'])
                user.is_owner = False
            elif user_type == UserType.OWNER:
                user = Owner.objects.get(id=payload['id'])
                user.is_owner = True
            else:
                raise exceptions.AuthenticationFailed('Invalid token.')
        except (Employee.DoesNotExist, Owner.DoesNotExist):
            raise exceptions.AuthenticationFailed('Invalid token.')

        # A password change (or reset by an admin) revokes every older token.
        if not hmac.compare_digest(str(payload.get('pv', '')), password_fingerprint(user)):
            raise exceptions.AuthenticationFailed('Session revoked, sign in again.')
        return (user, parts[1])


class GenericRoleBasedPermission(permissions.BasePermission):
    """Dynamic RBAC.

    Every view declares a `functionality_type` (e.g. RAW_MATERIAL, SHIFT, MENU_ITEM).
    The HTTP method maps to an action (GET=read, POST=create, DELETE=delete,
    PUT/PATCH=update). Employees are allowed if their Role has the
    (functionality, action) Permission row: roles are edited live in the Django
    admin, no deploy needed. Owners get the matrix defined in UserHelper.
    """

    message = "Your role does not have permission for this action."

    def has_permission(self, request, view):
        request_type = AuthHelper.request_method_to_permission_type(request.method)
        if request.user.is_owner:
            perms = request.user.get_permissions()
            functionality_type = Helper.get_functionality_type_verbose(view.functionality_type)
            permission_type = Helper.get_permission_type_verbose(request_type)
            return perms.get(functionality_type, {}).get(f"can_{permission_type}", False)
        return request.user.role.permissions.filter(
            functionality=view.functionality_type,
            type=request_type
        ).exists()


class IsEmployee(permissions.BasePermission):
    """For "my ..." endpoints (my schedule, my earnings) that only make sense for staff."""

    message = "Only employees can use this endpoint."

    def has_permission(self, request, view):
        return not request.user.is_owner
