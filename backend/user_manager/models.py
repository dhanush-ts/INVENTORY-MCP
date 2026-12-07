from django.contrib.auth.hashers import make_password
from django.db import models
from restaurant.models import *
from .helper import UserHelper
from utils.types import *
from utils.choices import *
from authentication.models import Role


class BaseUser(models.Model):
    first_name = models.CharField("First Name", max_length=255)
    last_name = models.CharField("Last Name", max_length=255)
    email = models.EmailField('Email Address', null=True, blank=True)
    mobile_number = models.CharField(max_length=15, unique=True)
    profile_photo = models.ImageField(upload_to='profile_photos/', null=True, blank=True,default='profile_photos/default.png')
    password = models.CharField(max_length=255, default='Changeme@123')  
    fcm_token = models.TextField(blank=True, null=True) 

    def save(self, *args, **kwargs):
        if not self.password.startswith('pbkdf2_sha256$'):
            self.password = make_password(self.password)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Owner(BaseUser):
    restaurant = models.ForeignKey(Restaurant, null=True, on_delete=models.SET_NULL)

    def get_permissions(self):
        permissions = {
            func[1]: {
                f"can_{type[1]}": False for type in Choice.permission_choices
            }
            for func in Choice.functionality_choices
        }

        for func_type, included_types in UserHelper.get_owner_permissions().items():
            func_name = dict(Choice.functionality_choices)[func_type]
            for perm_type in included_types:
                perm_name = dict(Choice.permission_choices)[perm_type]
                permissions[func_name][f"can_{perm_name}"] = True

        return permissions

    def __str__(self):
        return f"{self.restaurant} - {self.first_name}"


class Employee(BaseUser):
    employee_id = models.CharField('Employee ID', max_length=255)
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    salary = models.PositiveIntegerField(blank=True, null=True)

    def get_permissions(self):
        permissions = {
            func[1] : {
                f"can_{type[1]}" : False for type in Choice.permission_choices
            }
            for func in Choice.functionality_choices
        }
        role_permissions = self.role.permissions.all()
        for perm in role_permissions:
            func = perm.get_functionality_display()
            type = perm.get_type_display()
            if func in permissions:
                permissions[func][f"can_{type}"] = True
        return permissions

    class Meta:
        unique_together = ('employee_id', 'branch')
    
    def __str__(self):
        return f"{self.employee_id} - {self.first_name} - {self.role}"


class EmployeeAvailability(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    day = models.PositiveSmallIntegerField(choices=Choice.day_choices)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        unique_together = ('employee', 'day', 'start_time', 'end_time')

    def __str__(self):
        return f"{self.employee} {self.get_day_display()}: {self.start_time} - {self.end_time}"
