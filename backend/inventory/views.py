from django.db.models import Count, Q
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from authentication.custom_auth import *
from user_manager.models import *
from utils.choices import Choice
from utils.helper import Helper
from utils.tenancy import get_scoped, scope

from .models import *
from .serializers import *


class QRCodeAPIView(generics.RetrieveUpdateDestroyAPIView):
    """A physical QR label on a box of stock.

    Unassigned labels (no raw material yet) are a shared pool printed in batches, so
    scanning one is allowed for anyone with QR permission. Once a label is mapped
    to a raw material it belongs to that branch's tenant, and other tenants get 404.
    """
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    lookup_field = 'id'
    functionality_type = FunctionalityType.QRCODE
    serializer_class = QRCodeSerializer

    def get_queryset(self):
        from utils.tenancy import allowed_branch_ids
        return QRCode.objects.filter(
            Q(raw_material__isnull=True) |
            Q(raw_material__branch_id__in=allowed_branch_ids(self.request.user))
        )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if request.data.get('raw_material') and instance.raw_material:
            return Response({'detail': 'QRcode already mapped with a raw material'}, status=status.HTTP_400_BAD_REQUEST)

        # Only this tenant's raw materials and stages can be attached to a label.
        if request.data.get('raw_material'):
            get_scoped(RawMaterial.objects.all(), request, id=request.data.get('raw_material'))
        if request.data.get('stage') not in (None, ''):
            get_scoped(Stage.objects.all(), request, id=request.data.get('stage'))

        request.data['scanned_by'] = self.request.user.id
        if request.data.get('condition') is not None:
            request.data['condition'] = Helper.get_condition_no(request.data.get('condition'))
        if request.data.get('stage', None) != None and instance.condition != ConditionType.EXPIRED:
            # FIFO: the oldest usable box of this material must move first
            stocks = QRCode.objects.filter(
                        raw_material=instance.raw_material,
                        available_percent__gt=0,
                        stage=instance.stage
                    ).exclude(condition=ConditionType.EXPIRED).order_by('expiry_at', 'last_scanned_at')
            if stocks.exists() and stocks[0] != instance:
                return Response({'detail': 'Select an older stock first'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = QRCodeUpdateSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        qrcode = serializer.save()
        return Response(self.get_serializer(qrcode).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.clear_qrcode()
        instance.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RawMaterialAPIView(generics.ListCreateAPIView, generics.DestroyAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.RAW_MATERIAL
    serializer_class = RawMaterialSerializer
    lookup_field = 'id'

    def get_object(self):
        return get_scoped(RawMaterial.objects.all(), self.request, id=self.kwargs.get('id'))

    def get(self, request, *args, **kwags):
        branch_id = Helper.get_branch_id(self.request)
        queryset = RawMaterial.objects.filter(branch=branch_id).order_by('name')
        stages = list(Stage.objects.filter(branch=branch_id))
        serializer = self.get_serializer(queryset, many=True)
        response = serializer.data
        for resp in response:
            resp['stock_details'] = [{
                'stage': stage.stage,
                'count': QRCode.objects.filter(raw_material=resp['id'], stage=stage).count(),
            } for stage in stages]
        return Response(response, status=status.HTTP_200_OK)

    def create(self, request, *args, **kwargs):
        request.data['branch'] = Helper.get_branch_id(request)
        request.data['quantity_metric'] = Helper.get_quantity_metric_no(request.data.get('quantity_metric'))
        request.data['usage_metric'] = Helper.get_usage_metric_no(request.data.get('usage_metric'))
        return super().create(request, *args, **kwargs)


class AdditionalAPIView(APIView):
    """Lookup lists for forms: stages of the branch, metrics, conditions, roles."""
    authentication_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        branch = Helper.get_branch_id(request)
        return Response({
            "stages": StageSerializer(Stage.objects.filter(branch=branch), many=True).data,
            "quantity_metrics": [choice[1] for choice in Choice.quantity_metric_choices],
            "usage_metrics": [choice[1] for choice in Choice.usage_metric_choices],
            "conditions": [cond[1] for cond in Choice.condition_choices],
            "employee_types": [employee[1] for employee in Choice.employee_type_choices],
            "machine_condition_metrics": [metric[1] for metric in Choice.machine_condition_measuring_metric_choices],
        }, status=status.HTTP_200_OK)


class StockListAPIView(generics.ListAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.STOCK
    serializer_class = QRCodeSerializer

    def get_queryset(self):
        return QRCode.objects.filter(
                raw_material__branch=Helper.get_branch_id(self.request),
                raw_material__isnull=False
            ).order_by('raw_material__name', 'stage')


class StockStatsAPIView(APIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.STOCK

    def get(self, request, *args, **kwargs):
        branch_id = Helper.get_branch_id(request)
        base = QRCode.objects.filter(raw_material__branch=branch_id, raw_material__isnull=False)
        stages = list(Stage.objects.filter(branch=branch_id))
        conditions = dict(Choice.condition_choices)

        # Annotation aliases are generated (c_1, s_7, ...), never taken from data:
        # stage names are user-defined text and must not become SQL identifiers.
        annotations = {'total_count': Count('id'),
                       'partially_used': Count('id', filter=Q(available_percent__lt=100))}
        annotations.update({f'c_{key}': Count('id', filter=Q(condition=key)) for key in conditions})
        annotations.update({f's_{stage.id}': Count('id', filter=Q(stage=stage)) for stage in stages})
        rows = base.values('raw_material__id').annotate(**annotations)

        materials = {m.id: m for m in RawMaterial.objects.filter(id__in=[r['raw_material__id'] for r in rows])}
        result = [{
            'raw_material': RawMaterialSerializer(materials[row['raw_material__id']]).data,
            'total': row['total_count'],
            'partially_used': row['partially_used'],
            'condition_wise': {label: row[f'c_{key}'] for key, label in conditions.items()},
            'stage_wise': {stage.stage: row[f's_{stage.id}'] for stage in stages},
        } for row in rows]
        return Response(result, status=status.HTTP_200_OK)
