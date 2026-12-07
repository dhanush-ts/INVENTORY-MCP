from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from utils.types import *

from .custom_auth import IsAuthenticated
from .helper import AuthHelper

# Compared against when the mobile number is unknown, so a miss costs the same time
# as a wrong password and response timing can't reveal which numbers are registered.
_DUMMY_HASH = make_password("timing-equaliser")


class LoginIPThrottle(SimpleRateThrottle):
    """Brute-force guard per client IP."""
    scope = "login_ip"

    def get_rate(self):
        return settings.LOGIN_IP_RATE_LIMIT

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LoginAccountThrottle(SimpleRateThrottle):
    """Brute-force guard per account, so rotating IPs doesn't help either."""
    scope = "login_account"

    def get_rate(self):
        return settings.LOGIN_RATE_LIMIT

    def get_cache_key(self, request, view):
        mobile_no = str(request.data.get("mobile_no", "")).strip() if hasattr(request, "data") else ""
        if not mobile_no:
            return None
        return self.cache_format % {"scope": self.scope, "ident": mobile_no}


class LoginAPIView(APIView):
    throttle_classes = [LoginIPThrottle, LoginAccountThrottle]

    def post(self, request):
        mobile_no = str(request.data.get('mobile_no') or '').strip()
        password = request.data.get('password') or ''
        if not mobile_no or not password:
            return Response({'detail': 'Mobile number and password are required'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            user, user_type = AuthHelper.get_user(mobile_no)
        except Exception:
            check_password(password, _DUMMY_HASH)
            user = None
        # One answer for "no such user" and "wrong password": no account enumeration.
        if user is None or not check_password(password, user.password):
            return Response({'detail': 'Invalid mobile number or password'},
                            status=status.HTTP_401_UNAUTHORIZED)

        token = AuthHelper.generate_token(user, user_type)
        return Response({
            "token": token,
            "user_type": "owner" if user_type == UserType.OWNER else user.role.get_employee_type_display(),
        }, status=status.HTTP_200_OK)


class ChangePasswordAPIView(APIView):
    authentication_classes = [IsAuthenticated]
    throttle_classes = [LoginIPThrottle]

    def patch(self, request):
        user = request.user
        current_password = request.data.get('current_password') or ''
        new_password = request.data.get('new_password') or ''
        if not check_password(current_password, user.password):
            return Response({"detail": "Wrong Password"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_password(new_password)
        except DjangoValidationError as e:
            return Response({"detail": " ".join(e.messages)}, status=status.HTTP_400_BAD_REQUEST)
        user.password = make_password(new_password)
        user.save()
        # Every older token is now invalid (see password_fingerprint); hand back a
        # fresh one so the session that made the change keeps working.
        user_type = UserType.OWNER if user.is_owner else UserType.EMPLOYEE
        return Response({'detail': 'Successfully changed',
                         'token': AuthHelper.generate_token(user, user_type)},
                        status=status.HTTP_200_OK)


class PermissionsAPIView(APIView):
    """The caller's live permission matrix: {functionality: {can_read, can_create, ...}}.
    The web sidebar and the MCP server both build their menus/tool lists from it."""
    authentication_classes = [IsAuthenticated]

    def get(self, request):
        return Response(request.user.get_permissions(), status=status.HTTP_200_OK)
