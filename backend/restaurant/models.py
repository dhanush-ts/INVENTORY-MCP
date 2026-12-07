from django.db import models
from utils.choices import Choice
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.validators import MinValueValidator, MaxValueValidator
from utils.notification_helper import NotificationHelper


class Restaurant(models.Model):
    name = models.CharField(max_length=255)
    logo = models.ImageField(upload_to='restaurant_logos/', default='restaurant_logos/default.png')
    
    def __str__(self):
        return f"{self.name}"


class Branch(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE)
    photo = models.ImageField(upload_to='branch_photos/', default='branch_photos/default.png')
    location = models.CharField(max_length=255)
    address = models.TextField(null=True, blank=True)
    contact_number = models.CharField(max_length=15, null=True, blank=True)

    class Meta:
        unique_together = ('restaurant', 'location')

    def __str__(self):
        return f"{self.restaurant} - {self.location}"

@receiver(post_save, sender=Branch)
def create_basic_pay_details(sender, instance, created, **kwargs):
    if created:
        for k, _ in Choice.employee_type_choices:
            EmployeePay.objects.create(
                branch=instance,
                employee_type=k,
                pay_per_hour=0,
                overtime_extra_pay_percent=0
            )


class Shift(models.Model):
    name = models.CharField(max_length=100)
    start_time = models.TimeField()
    end_time = models.TimeField()
    day = models.PositiveSmallIntegerField(choices=Choice.day_choices)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('day', 'branch', 'start_time', 'end_time')

    def __str__(self):
        return f"{self.name} on {self.get_day_display()} ({self.start_time}-{self.end_time})"

@receiver(post_save, sender=Shift)
def add_default_requirements(sender, instance, created, **kwargs):
    if created:
        for k, _ in Choice.employee_type_choices:
            EmployeeRequirement(
                shift=instance,
                employee_type=k,
                count=0
            ).save()

    
class EmployeeRequirement(models.Model):
    shift = models.ForeignKey(Shift, on_delete=models.CASCADE)
    employee_type = models.PositiveSmallIntegerField(choices=Choice.employee_type_choices)
    count = models.PositiveSmallIntegerField()

    class Meta:
        unique_together = ('shift', 'employee_type')

    def  __str__(self):
        return f"{self.shift.name} - {self.get_employee_type_display()} - {self.count}"
    

class EmployeePay(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    employee_type = models.PositiveSmallIntegerField(choices=Choice.employee_type_choices)
    pay_per_hour = models.PositiveIntegerField()
    overtime_extra_pay_percent = models.PositiveSmallIntegerField(validators=[MinValueValidator(0), MaxValueValidator(100)])

    def __str__(self):
        return f"{self.branch} : {self.get_employee_type_display()} - Basic: {self.pay_per_hour} - Overtime: {self.overtime_extra_pay_percent}%"


class Machine(models.Model):
    name = models.CharField(max_length=100)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    upper_bound = models.IntegerField()
    lower_bound = models.IntegerField()
    normal_level = models.IntegerField()
    metric = models.PositiveSmallIntegerField(choices=Choice.machine_condition_measuring_metric_choices)

    def __str__(self):
        return f"{self.name}"
    

class MachineConditionRecord(models.Model):
    machine = models.ForeignKey(Machine, on_delete=models.CASCADE)
    recorded_on = models.DateField()
    morning_value = models.IntegerField(null=True, blank=True)
    afternoon_value = models.IntegerField(null=True, blank=True)
    evening_value = models.IntegerField(null=True, blank=True)

    def __str__(self):
        return f"{self.machine}: {self.recorded_on}"
    
@receiver(post_save, sender=MachineConditionRecord)
def notify_manager_abt_machine(sender, instance, created, **kwargs):
    if not created:
        NotificationHelper.send_notification_regarding_machine_condition(instance)
