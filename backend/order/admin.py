from django.contrib import admin
from .models import *


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ['raw_material', 'usage', 'usage_metric']
    list_filter = ['raw_material__usage_metric']

    def usage_metric(self, instance):
        return instance.raw_material.get_usage_metric_display()


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ['name', 'price']

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.filter(is_deleted=False)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ('menu_item', 'quantity', 'excluded_ingredients')

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['order_id', 'ordered_at', 'branch', 'total_cost']
    readonly_fields = ['ordered_at', 'total_cost']    
    list_filter = ['branch']
    inlines = [OrderItemInline] 

    def order_id(self, instance):
        return f"Order #{instance.id}"

    def total_cost(self, instance):
        return instance.total_cost()


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'menu_item', 'quantity']
    list_filter = ['order', 'menu_item']
