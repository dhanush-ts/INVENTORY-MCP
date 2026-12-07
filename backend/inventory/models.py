from django.db import models
from restaurant.models import Branch
from utils.choices import Choice
from user_manager.models import BaseUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.conf import settings
from django.db.models.signals import post_delete
from django.dispatch import receiver
import os


class RawMaterial(models.Model):
    name = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField()
    quantity_metric = models.PositiveSmallIntegerField(choices=Choice.quantity_metric_choices)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    usage = models.PositiveIntegerField(null=True, blank=True)
    usage_metric = models.PositiveSmallIntegerField(choices=Choice.usage_metric_choices)

    class Meta:
        unique_together = ('name', 'quantity', 'quantity_metric', 'branch')

    def __str__(self):
        return f"{self.name} - {self.quantity} {self.get_quantity_metric_display()}"


class Stage(models.Model):
    stage = models.CharField(max_length=255)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('stage', 'branch')

    def __str__(self):
        return f"{self.stage}" 


class QRCode(models.Model):
    id = models.CharField(max_length=255, primary_key=True)
    image = models.ImageField(upload_to='qr_codes/')
    raw_material = models.ForeignKey(RawMaterial, blank=True, null=True, on_delete=models.SET_NULL)
    stage = models.ForeignKey(Stage, blank=True, null=True, on_delete=models.SET_NULL)
    expiry_at = models.DateTimeField(null=True, blank=True)
    condition = models.PositiveSmallIntegerField(null=True, blank=True, choices=Choice.condition_choices)
    scanned_by = models.ForeignKey(BaseUser, on_delete=models.SET_NULL, null=True, blank=True)
    last_scanned_at = models.DateTimeField(auto_now=True)
    location = models.CharField(max_length=100, blank=True, null=True)
    cost = models.PositiveIntegerField(null=True, blank=True)
    available_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )

    def __str__(self):
        return self.id
    
    def clear_qrcode(self):
        self.raw_material = None
        self.stage = None
        self.condition = None
        self.location = None
        self.expiry_at = None
        self.scanned_by = None
        self.cost = None
        self.available_percent = None

    
    def save(self, *args, **kwargs):
        if self.raw_material:
            if self.available_percent is None:
                self.available_percent = 100
            elif self.available_percent == 0:
                self.clear_qrcode()
        super().save(*args, **kwargs)




@receiver(post_delete, sender=QRCode)
def delete_qr_code_from_storage(sender, instance, **kwargs):
    try:
        img_path = os.path.join(settings.MEDIA_ROOT, str(instance.image))
        if os.path.isfile(img_path):
            os.remove(img_path)
    except Exception as e:
        print(e)


@receiver(post_delete, sender=RawMaterial)
def reset_qrcode_fields(sender, instance, **kwargs):
    qr_codes = QRCode.objects.filter(raw_material=instance)

    for qr_code in qr_codes:
        qr_code.raw_material = None
        qr_code.stage = None
        qr_code.condition = None
        qr_code.expiry_at = None
        qr_code.scanned_by = None
        qr_code.cost = None
        qr_code.location = None
        qr_code.available_percent = None
        qr_code.save() 
