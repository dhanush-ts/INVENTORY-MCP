import logging
from datetime import date, datetime, timedelta

from django.conf import settings
from django.db.models import F, Q
from django.utils.timezone import now
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from authentication.custom_auth import *
from inventory.models import QRCode, RawMaterial
from utils.helper import Helper
from utils.tenancy import get_scoped, scope
from utils.uploads import validate_image

from .models import *
from .serializers import *

log = logging.getLogger(__name__)


class AssistantUnavailable(Exception):
    """The optional Gemini integration is not configured or not reachable."""


def ask_gemini(prompt: str) -> str:
    if not settings.GEMINI_API_KEY:
        raise AssistantUnavailable("not configured")
    import google.generativeai as genai

    genai.configure(api_key=settings.GEMINI_API_KEY)
    try:
        return genai.GenerativeModel(settings.GEMINI_MODEL).generate_content(prompt).text
    except Exception as exc:  # quota, revoked key, network...
        log.warning("Gemini call failed: %s", exc)
        raise AssistantUnavailable(str(exc)) from exc


class ChatBotAPIView(APIView):
    """Inventory assistant: answers questions about the CURRENT branch's stock only."""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.STOCK

    def get(self, request, *args, **kwargs):
        query = (request.query_params.get('query') or '').strip()
        if not query:
            return Response({'detail': 'query is required'}, status=status.HTTP_400_BAD_REQUEST)
        branch_id = Helper.get_branch_id(request)
        raw_materials = list(RawMaterial.objects.filter(branch_id=branch_id).values(
            'id', 'name', 'quantity', 'quantity_metric', 'usage', 'usage_metric'))
        stock = list(QRCode.objects.filter(raw_material__branch_id=branch_id).values(
            'raw_material__name', 'stage__stage', 'condition', 'expiry_at', 'available_percent',
            'location', 'cost'))
        prompt = (
            "You are the inventory assistant of one restaurant branch. Answer using only "
            "the data below. Respond in plain text without bold, italics or markdown.\n\n"
            f"Question: {query}\n\nRaw materials: {raw_materials}\n\nStock items: {stock}"
        )
        try:
            answer = ask_gemini(prompt)
        except AssistantUnavailable:
            return Response({'detail': 'The inventory assistant is temporarily unavailable.'},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({'Response': answer}, status=status.HTTP_200_OK)


class BranchAPIView(generics.ListCreateAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    serializer_class = BranchOnlySerializer
    functionality_type = FunctionalityType.BRANCH

    def get_queryset(self):
        user = self.request.user
        if user.is_owner:
            return Branch.objects.filter(restaurant=user.restaurant).order_by('id')
        return Branch.objects.filter(id=user.branch.id)

    def get(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        if not queryset.exists():
            return Response({"restaurant": None, "branches": []}, status=status.HTTP_200_OK)
        restaurant = queryset[0].restaurant
        restaurant_serializer = RestaurantWithOwnerSerializer(restaurant, context={'request': request})
        branch_serializer = self.get_serializer(queryset, many=True)
        return Response({
            "restaurant": restaurant_serializer.data,
            "branches": branch_serializer.data,
        }, status=status.HTTP_200_OK)

    def create(self, request, *args, **kwargs):
        if not request.user.is_owner or request.user.restaurant_id is None:
            return Response({'detail': 'Only restaurant owners can add branches'},
                            status=status.HTTP_403_FORBIDDEN)
        location = (request.data.get('location') or '').strip()
        if not location:
            return Response({'detail': 'location is required'}, status=status.HTTP_400_BAD_REQUEST)
        photo = request.FILES.get('photo')
        if photo is not None:
            validate_image(photo)
        if Branch.objects.filter(restaurant=request.user.restaurant, location=location).exists():
            return Response({'detail': 'A branch with this location already exists'},
                            status=status.HTTP_400_BAD_REQUEST)
        branch = Branch(
            restaurant=request.user.restaurant,
            location=location,
            address=request.data.get('address'),
            contact_number=request.data.get('contact_number'),
        )
        if photo is not None:
            branch.photo = photo
        branch.save()
        return Response({'detail': 'Success', 'id': branch.id}, status=status.HTTP_201_CREATED)


class ShiftAPIView(generics.ListCreateAPIView, generics.UpdateAPIView, generics.DestroyAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    serializer_class = ShiftSerializer
    functionality_type = FunctionalityType.SHIFT
    lookup_field = 'id'

    def get_queryset(self):
        if 'id' in self.kwargs:  # detail: any branch of the caller's tenant
            return scope(Shift.objects.all(), self.request)
        return scope(Shift.objects.all(), self.request, current_branch=True).order_by('day', 'start_time')

    def create(self, request, *args, **kwargs):
        request.data['branch'] = Helper.get_branch_id(request)
        request.data['day'] = Helper.get_day_no(request.data['day'])
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        day = request.data.get('day')
        if day:
            request.data['day'] = Helper.get_day_no(day)
        request.data['branch'] = instance.branch_id  # a shift can't be moved to another tenant
        return super().update(request, *args, **kwargs)


class EmployeeRequirementAPIView(generics.ListAPIView, generics.UpdateAPIView):
    """GET /emp-requirement/<shift id>/  ·  PATCH /emp-requirement/<requirement id>/"""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    serializer_class = EmployeeRequirementSerializer
    functionality_type = FunctionalityType.EMP_REQUIREMENT
    lookup_field = 'id'

    def get_queryset(self):
        qs = scope(EmployeeRequirement.objects.all(), self.request, 'shift__branch')
        if self.request.method == 'GET':
            return qs.filter(shift__id=self.kwargs.get('id'))
        return qs


class EmployeePayAPIView(generics.ListAPIView, generics.UpdateAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    serializer_class = EmployeePaySerializer
    functionality_type = FunctionalityType.EMPLOYEE_PAY
    lookup_field = 'id'

    def get_queryset(self):
        if self.request.method == 'GET':
            return scope(EmployeePay.objects.all(), self.request, current_branch=True)
        return scope(EmployeePay.objects.all(), self.request)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if not request.user.is_owner and request.user.role.employee_type == EmployeeType.MANAGER and instance.employee_type == EmployeeType.MANAGER:
            return Response(
                {"detail": "Managers are not allowed to edit other managers' details."},
                status=status.HTTP_403_FORBIDDEN
            )
        return super().update(request, *args, **kwargs)


class MachineAPIView(generics.ListCreateAPIView, generics.DestroyAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    serializer_class = MachineSerializer
    functionality_type = FunctionalityType.MACHINE
    lookup_field = 'id'

    def get_queryset(self):
        if self.request.method == 'GET':
            return scope(Machine.objects.all(), self.request, current_branch=True)
        return scope(Machine.objects.all(), self.request)

    def create(self, request, *args, **kwargs):
        request.data['branch'] = Helper.get_branch_id(request)
        request.data['metric'] = Helper.get_machine_metric_no(request.data.get('metric'))
        return super().create(request, *args, **kwargs)


class MachineConditionRecordAPIView(APIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.MACHINE_CONDITION

    def get(self, request, *args, **kwargs):
        try:
            if kwargs.get('action') == 'chart':
                since = now().date() - timedelta(days=10)
                machine_instance = get_scoped(Machine.objects.all(), request, id=kwargs.get('id'))
                queryset = MachineConditionRecord.objects.filter(
                    recorded_on__gte=since, machine=machine_instance,
                ).order_by('recorded_on')
                return Response({
                    'machine': MachineSerializer(machine_instance).data,
                    'records': MachineConditionRecordSerializer(queryset, many=True, context={'no_machine': True}).data,
                }, status=status.HTTP_200_OK)
            elif kwargs.get('action') == 'overall':
                records = MachineConditionRecord.objects.select_related('machine')
                if kwargs.get('id') == 'abnormal':
                    # current branch for owners who pick one, else every branch they own
                    if request.user.is_owner and not request.query_params.get('branch'):
                        records = scope(records, request, 'machine__branch')
                    else:
                        records = scope(records, request, 'machine__branch', current_branch=True)
                    queryset = records.filter(
                        Q(morning_value__lt=F('machine__lower_bound')) | Q(morning_value__gt=F('machine__upper_bound')) |
                        Q(afternoon_value__lt=F('machine__lower_bound')) | Q(afternoon_value__gt=F('machine__upper_bound')) |
                        Q(evening_value__lt=F('machine__lower_bound')) | Q(evening_value__gt=F('machine__upper_bound'))
                    ).order_by('-recorded_on')
                else:
                    queryset = scope(records, request, 'machine__branch', current_branch=True).filter(
                        recorded_on=kwargs.get('id'))
                return Response(MachineConditionRecordSerializer(queryset, many=True).data,
                                status=status.HTTP_200_OK)
            return Response({'detail': 'Invalid request'}, status=status.HTTP_400_BAD_REQUEST)
        except exceptions.APIException:
            raise
        except Exception as e:
            log.exception("machine condition read failed")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        machine = get_scoped(Machine.objects.all(), request, id=kwargs.get('id'))
        try:
            record, _ = MachineConditionRecord.objects.get_or_create(
                machine=machine,
                recorded_on=datetime.now().date()
            )
            when = request.data.get('when')
            value = request.data.get('value')
            if value is None:
                raise Exception('value is required')
            if when == 'morning':
                if record.morning_value is not None:
                    raise Exception('Already recorded for morning')
                record.morning_value = value
            elif when == 'afternoon':
                if record.afternoon_value is not None:
                    raise Exception('Already recorded for afternoon')
                record.afternoon_value = value
            elif when == 'evening':
                if record.evening_value is not None:
                    raise Exception('Already recorded for evening')
                record.evening_value = value
            else:
                raise Exception('Invalid when')
            record.save()
            return Response({'detail': 'Success'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
