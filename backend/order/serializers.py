from rest_framework import serializers

from utils.types import ConditionType, MetricType
from .models import *
from inventory.models import QRCode

class IngredientSerializer(serializers.ModelSerializer):
    name  = serializers.SerializerMethodField()
    usage_metric = serializers.SerializerMethodField()

    def get_name(self, instance):
        return instance.raw_material.name 
    
    def get_usage_metric(self, instance):
        return instance.raw_material.get_usage_metric_display()
    
    class Meta:
        model = Ingredient
        exclude = ('raw_material',)


class MenuItemSerializer(serializers.ModelSerializer):
    ingredients = IngredientSerializer(many=True)
    is_available = serializers.SerializerMethodField()

    def get_is_available(self, instance: MenuItem):
        for ingredient in instance.ingredients.all():
            usage = ingredient.usage
            stocks = QRCode.objects.filter(raw_material=ingredient.raw_material, stage__stage="Kitchen").exclude(condition=ConditionType.EXPIRED)

            if not stocks:
                return False
            
            total_usable = 0
            
            for stock in stocks:
                raw_material = stock.raw_material
                usable = raw_material.quantity * stock.available_percent
                if raw_material.usage_metric == MetricType.PIECE:
                    usable = usable * raw_material.usage
                elif raw_material.usage_metric == MetricType.GRAM:
                    if raw_material.quantity_metric == MetricType.KG:
                        usable = usable * 1000
                elif raw_material.usage_metric == MetricType.ML:
                    if raw_material.quantity_metric == MetricType.LTR:
                        usable = usable * 1000

                total_usable += usable

                if total_usable >= usage:
                    break
            if total_usable < usage:
                return False

        return True

    class Meta:
        model = MenuItem
        exclude = ['is_deleted']


    
class OrderItemSerializer(serializers.ModelSerializer):
    menu_item = serializers.CharField(source="menu_item.name", read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["id", "menu_item", "quantity", "total_price"]

    def get_total_price(self, obj):
        return obj.quantity * obj.menu_item.price if obj.menu_item else 0


class OrderSerializer(serializers.ModelSerializer):
    order_items = OrderItemSerializer(many=True, read_only=True)
    total_cost = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ["id", "ordered_at", "order_items", "total_cost"]

    def get_total_cost(self, obj):
        return obj.total_cost()