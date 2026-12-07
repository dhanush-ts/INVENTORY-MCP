from django.contrib import admin
from .models import *

@admin.register(Owner)
class OwnerAdmin(admin.ModelAdmin):
    list_display = ['name', 'mobile_number', 'restaurant']
    list_filter = ['restaurant__name']
    search_fields = ['first_name', 'mobile_number', 'restaurant__name', 'email']
    readonly_fields = ['fcm_token']
    exclude = ['password']

    def name(self, owner):
        return owner.first_name + " " + owner.last_name


@admin.register(Employee)
class Employee(admin.ModelAdmin):
    list_display = ['name', 'mobile_number', 'employee_type', 'branch']
    list_filter = ['role__employee_type', 'branch__restaurant__name']
    search_fields = ['first_name', 'mobile_number', 'branch__location', 'branch_restaurant__name']
    readonly_fields = ['fcm_token']
    exclude = ['password']

    def name(self, employee):
        return employee.first_name + " " + employee.last_name
    
    def employee_type(self, employee):
        return employee.role.get_employee_type_display()


@admin.register(EmployeeAvailability)
class EmployeeAvailabilityAdmin(admin.ModelAdmin):
    list_display = ['employee', 'day', 'timing']
    search_fields = ['employee__employee_id', 'employee__email']
    list_filter = ['employee__employee_id', 'day']

    def timing(self, availability):
        return f"{availability.start_time} - {availability.end_time}"
