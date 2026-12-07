from collections import defaultdict
from typing import Iterable
from django.http import QueryDict
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics, status
from authentication.custom_auth import *
from inventory.serializers import RawMaterialSerializer
from utils.helper import Helper
from .serializers import *
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from datetime import timedelta
from .models import *
from decimal import Decimal, ROUND_DOWN
from user_manager.models import *
from django.db import IntegrityError, transaction
import math
from datetime import timedelta, datetime
from rest_framework.parsers import MultiPartParser
from utils.tenancy import allowed_branch_ids, get_scoped, scope
from utils.uploads import validate_spreadsheet
import logging

log = logging.getLogger(__name__)


def tenant_menu_items(request, current_branch=True):
    """Menu items belong to a branch through their ingredients' raw materials."""
    qs = MenuItem.objects.filter(is_deleted=False)
    if current_branch:
        qs = qs.filter(ingredients__raw_material__branch=Helper.get_branch_id(request))
    else:
        qs = qs.filter(ingredients__raw_material__branch__in=allowed_branch_ids(request.user))
    return qs.distinct()



class MenuItemAPIView(generics.ListCreateAPIView, generics.DestroyAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.MENU_ITEM
    serializer_class = MenuItemSerializer
    lookup_field = 'id'

    def get_queryset(self):
        if 'id' in self.kwargs:  # delete: any branch of the caller's tenant
            return tenant_menu_items(self.request, current_branch=False)
        return tenant_menu_items(self.request)

    def create(self, request, *args, **kwargs):
        try:
            branch_id = Helper.get_branch_id(request)
            raw = request.data.get('ingredients') or []
            if not raw:
                return Response({'detail': 'At least one ingredient is required'}, status=status.HTTP_400_BAD_REQUEST)
            parsed = []
            for ingredient in raw:
                raw_material_id = ingredient.get('raw_material')
                usage = ingredient.get('usage')
                if not raw_material_id or not usage:
                    return Response({'detail': 'Invalid ingredient data'}, status=status.HTTP_400_BAD_REQUEST)
                # ingredients must come from THIS branch's raw materials
                if not RawMaterial.objects.filter(id=raw_material_id, branch_id=branch_id).exists():
                    return Response({'detail': f'Raw material {raw_material_id} not found'}, status=status.HTTP_404_NOT_FOUND)
                parsed.append((raw_material_id, usage))
            with transaction.atomic():
                menuitem = MenuItem.objects.create(
                        price = request.data.get('price'),
                        name = request.data.get('name')
                    )
                ingredients = [Ingredient.objects.get_or_create(raw_material_id=rid, usage=usage)[0]
                               for rid, usage in parsed]
                menuitem.ingredients.set(ingredients)
            response = MenuItemSerializer(menuitem).data
            return Response(response, status=status.HTTP_201_CREATED)
        except Exception as e:
            print(e)
            return Response({'detail': str(e)}, status = status.HTTP_400_BAD_REQUEST)
    

class CustomerOrderAPIView(APIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.CUSTOMER_ORDER

    def post(self, request, *args, **kwargs):
        try:
            branch_id = Helper.get_branch_id(request)
            order_items = request.data
            if not isinstance(order_items, list) or not order_items:
                return Response({'detail': 'Send a list of {id, quantity, excluded_ingredients}'}, status=status.HTTP_400_BAD_REQUEST)
            with transaction.atomic():
                order_instance = Order.objects.create(branch_id=branch_id)
                for order_item in order_items:
                    menu_item_id = order_item.get('id')
                    quantity = order_item.get('quantity')
                    excluded_ingredients = order_item.get('excluded_ingredients') or []
                    if not isinstance(quantity, int) or quantity < 1:
                        raise ValueError('quantity must be a positive whole number')

                    menu_item = tenant_menu_items(request).filter(id=menu_item_id).first()
                    if menu_item is None:
                        raise MenuItem.DoesNotExist(f'Menu item {menu_item_id} not found')
                    # an excluded ingredient must be one of THIS item's ingredients
                    excluded_ingredients = list(menu_item.ingredients.filter(
                        id__in=[i for i in excluded_ingredients if isinstance(i, int)]
                    ).values_list('id', flat=True))
                    filtered_ingredients:Iterable[Ingredient] = menu_item.ingredients.exclude(id__in=excluded_ingredients)

                    for ingredient in filtered_ingredients:
                        usage = ingredient.usage
                        raw_material: RawMaterial = ingredient.raw_material
                        stocks = QRCode.objects.filter(
                                    raw_material=ingredient.raw_material, 
                                    stage__stage="Kitchen", 
                                    available_percent__gt=0
                                ).exclude(condition=ConditionType.EXPIRED)\
                                .order_by('last_scanned_at')

                        if not stocks:
                            raise IntegrityError('Stock not available')
                        
                        to_be_deducted = usage * quantity
                        usable = raw_material.quantity
                    
                        if raw_material.usage_metric == MetricType.PIECE:
                            usable = usable * raw_material.usage
                        elif raw_material.usage_metric == MetricType.GRAM:
                            if raw_material.quantity_metric == MetricType.KG:
                                usable = usable * 1000
                        elif raw_material.usage_metric == MetricType.ML:
                            if raw_material.quantity_metric == MetricType.LTR:
                                usable = usable * 1000

                        deduct_percent = Decimal(to_be_deducted / usable).quantize(Decimal('0.01'), rounding=ROUND_DOWN)

                        deduct_percent = deduct_percent * 100

                        for stock in stocks:
                            if deduct_percent > stock.available_percent:
                                deduct_percent -= stock.available_percent
                                stock.available_percent = 0
                            else:
                                stock.available_percent -= deduct_percent
                                deduct_percent = 0
                            stock.save()
                            if deduct_percent == 0:
                                break
                        
                        if deduct_percent !=0: 
                            raise IntegrityError(f"Stock not available for {menu_item.name}")

                    order_item_instance = OrderItem.objects.create(
                            order = order_instance,
                            menu_item_id = menu_item_id,
                            quantity = quantity
                        )
                    order_item_instance.excluded_ingredients.set(excluded_ingredients)
            return Response({'detail': 'Successfully created order'}, status=status.HTTP_201_CREATED)
        except IntegrityError as e:
            return Response({'detail': str(e)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        except MenuItem.DoesNotExist as e:
            return Response({'detail': str(e)}, status=status.HTTP_404_NOT_FOUND)
        except exceptions.APIException:
            raise
        except Exception as e:
            print(e)
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        

class PredictionAPIView(APIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.PREDICTION

    def get(self, request, *args, **kwargs):
        try:
            branch_id = Helper.get_branch_id(request)
            menu_items = tenant_menu_items(request)
            predictions = []
            days = int(request.query_params.get('days', 7))
            if not 1 <= days <= 90:
                return Response({'detail': 'days must be between 1 and 90'}, status=status.HTTP_400_BAD_REQUEST)
            for menu_item in menu_items:
                order_items = OrderItem.objects.filter(menu_item=menu_item, order__branch_id=branch_id).order_by('order__ordered_at')
                data = []
                for order_item in order_items:
                    data.append({'date': order_item.order.ordered_at.date(), 'sales': order_item.quantity})
                if len(data) < 3:
                    continue  # not enough history for ARIMA
                df = pd.DataFrame(data)
                df = df.groupby('date').agg({'sales': 'sum'}).reset_index()
                df.set_index('date', inplace=True)
                df.index = pd.to_datetime(df.index)
                df = df.asfreq('D', fill_value=0)
                model = ARIMA(df['sales'], order=(1, 1, 1))
                model_fit = model.fit()
                forecast = model_fit.forecast(steps=days)
                forecast_index = pd.date_range(df.index[-1] + timedelta(days=1), periods=days, freq='D')
                forecast_df = pd.DataFrame({'date': forecast_index, 'forecast_sales': forecast})
                forecast_df.set_index('date', inplace=True)

                forecast_data = forecast_df.reset_index().rename(columns={'index': 'date', 'forecast_sales': 'quantity'})
                forecast_data['date'] = forecast_data['date'].dt.strftime('%Y-%m-%d')
                forecast_data['quantity'] = forecast_data['quantity'].apply(math.ceil)

                predictions.append({
                    'menu_item': {
                        'id': menu_item.id,
                        'name': menu_item.name,
                    },
                    'prediction': forecast_data.to_dict(orient='records'), 
                })
            if kwargs.get('action') == 'sales':
                return Response(predictions, status=status.HTTP_200_OK)
            elif kwargs.get('action') == 'order':
                total = defaultdict(int)
                for prediction in predictions:
                    menu_item = menu_items.get(id=prediction['menu_item']['id'])
                    predicted_total_count = 0
                    for predicted in prediction['prediction']:
                        predicted_total_count += predicted['quantity']
                    
                    for ingredient in menu_item.ingredients.all():
                        total[ingredient.raw_material] += (ingredient.usage * predicted_total_count)

                order_prediction = []

                for raw_material, count in total.items():
                    one_box = Decimal(raw_material.quantity).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
                    if raw_material.usage_metric == MetricType.GRAM and raw_material.quantity_metric == MetricType.KG:
                            one_box = one_box * 1000
                    elif raw_material.usage_metric == MetricType.ML and raw_material.quantity_metric == MetricType.LTR:
                        one_box = one_box * 1000
                    elif raw_material.usage_metric == MetricType.PIECE:
                        one_box = one_box * raw_material.usage

                    in_stock = 0

                    for stock in QRCode.objects.filter(raw_material=raw_material, available_percent__gt=0).exclude(condition=ConditionType.EXPIRED):
                        stock_q = Decimal(raw_material.quantity).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
                        if raw_material.usage_metric == MetricType.GRAM and raw_material.quantity_metric == MetricType.KG:
                            stock_q = stock_q * 1000
                        elif raw_material.usage_metric == MetricType.ML and raw_material.quantity_metric == MetricType.LTR:
                            stock_q = stock_q * 1000
                        elif raw_material.usage_metric == MetricType.PIECE:
                            stock_q = stock_q * raw_material.usage
                        stock_q = stock.available_percent/100 * stock_q
                        in_stock += stock_q

                    predicted_boxes = (count / one_box) * Decimal('1.05')
                    if raw_material.usage_metric == MetricType.PIECE:
                        predicted_boxes = math.ceil(predicted_boxes/raw_material.usage)
                    else:
                        predicted_boxes = math.ceil(predicted_boxes)
                        
                    required_boxes = 0
                    if in_stock < count:
                        count -= in_stock
                        required_boxes = (count / one_box) * Decimal('1.05')
                        if raw_material.usage_metric == MetricType.PIECE:
                            required_boxes = math.ceil(required_boxes/raw_material.usage)
                        else:
                            required_boxes = math.ceil(required_boxes)

                    order_prediction.append({
                        "raw_material": RawMaterialSerializer(raw_material).data,
                        "predicted_boxes": predicted_boxes,
                        "required_boxes": required_boxes,
                    })

                return Response(order_prediction, status=status.HTTP_200_OK)
            else:
                return Response({'detail': 'Invalid request'}, status=status.HTTP_400_BAD_REQUEST)
        except exceptions.APIException:
            raise
        except Exception as e:
            log.exception("prediction failed")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class OrderHistory(APIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.ORDER_HISTORY
    
    def get(self, request, *args, **kwargs):
        try:
            date = datetime.strptime(self.kwargs.get('date'), '%Y-%m-%d')
        except ValueError:
            return Response({'detail': 'date must be YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
        queryset = Order.objects.filter(
                        branch=Helper.get_branch_id(request), 
                        ordered_at__date=date
                    )
        serializer = OrderSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class MenuItemExcelAPIView(APIView):
    """Bulk-create menu items from a spreadsheet:
    column A = name, B = price, C.. = "<raw material name> - <usage>"."""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]   # was misspelt `permissions_classed`: no RBAC check ran
    functionality_type = FunctionalityType.MENU_ITEM_EXCEL
    parser_classes = [MultiPartParser]

    def post(self, request, format=None):
        file = request.FILES.get('file')
        if not file:
            return Response({'error': 'No file uploaded'}, status=status.HTTP_400_BAD_REQUEST)
        validate_spreadsheet(file)
        branch_id = Helper.get_branch_id(request)

        try:
            df = pd.read_excel(file)
        except Exception:
            return Response({'error': 'Could not read the spreadsheet'}, status=status.HTTP_400_BAD_REQUEST)
        if len(df) > 500:
            return Response({'error': 'At most 500 rows per upload'}, status=status.HTTP_400_BAD_REQUEST)

        menu_data = []
        try:
            with transaction.atomic():
                for _, row in df.iterrows():
                    menu_item_name = str(row.iloc[0]).strip()
                    price = row.iloc[1]
                    ingredient_data = row.iloc[2:].dropna().tolist()

                    menu_item, _ = MenuItem.objects.get_or_create(name=menu_item_name, price=price, is_deleted=False)
                    for ingredient_entry in ingredient_data:
                        try:
                            name, usage = str(ingredient_entry).rsplit('-', 1)
                            name, usage = name.strip(), int(float(usage.strip()))
                        except ValueError:
                            raise ValueError(f'Invalid format for ingredient: {ingredient_entry}')
                        # look the material up in THIS branch only
                        raw_material = RawMaterial.objects.filter(name__iexact=name, branch_id=branch_id).first()
                        if raw_material is None:
                            raise ValueError(f'Unknown raw material in this branch: {name}')
                        ingredient, _ = Ingredient.objects.get_or_create(raw_material=raw_material, usage=usage)
                        menu_item.ingredients.add(ingredient)
                    menu_data.append(MenuItemSerializer(menu_item).data)
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(menu_data, status=status.HTTP_200_OK)
