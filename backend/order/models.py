from django.db import models
from inventory.models import RawMaterial
from django.utils.timezone import localtime
from restaurant.models import Branch


class Ingredient(models.Model):
    raw_material = models.ForeignKey(RawMaterial, on_delete=models.CASCADE)
    usage = models.PositiveBigIntegerField()

    def __str__(self):
        return f"{self.raw_material.name} - {self.usage} {self.raw_material.get_usage_metric_display()}"

class MenuItem(models.Model):
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    ingredients = models.ManyToManyField(Ingredient, related_name="menu_items")
    is_deleted = models.BooleanField(default=False)

    def __str__(self):
        return self.name
    
    def delete(self, *args, **kwargs):
        self.is_deleted = True
        self.save()


class Order(models.Model):
    ordered_at = models.DateTimeField(auto_now_add=True)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)

    def __str__(self):
        return f"Order #{self.id} - {localtime(self.ordered_at).strftime('%Y-%m-%d %H:%M:%S')}"
    
    def total_cost(self):
        return sum(order_item.quantity * order_item.menu_item.price for order_item in self.order_items.all())


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="order_items")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    excluded_ingredients = models.ManyToManyField(Ingredient, blank=True, related_name="excluded_ingredients")
    
    def __str__(self):
        return f"Order #{self.order.id} - {self.quantity} x {self.menu_item.name} "