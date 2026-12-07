from django.contrib import admin
from .models import *


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ['name']
    search_fields = ['name']


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ['location', 'restaurant']
    search_fields = ['location', 'restaurant__name', 'contact_number', 'address']
    list_filter = ['restaurant__name'] 
    # ordering = ['restaurant__name']


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ['name', 'timing', 'day', 'branch']
    search_fields = ['name', 'branch__restaurant__name']
    list_filter = ['branch__restaurant__name', 'day']

    def timing(self, shift):
        return f"{shift.start_time} to {shift.end_time}"


@admin.register(EmployeeRequirement)
class EmployeeRequirementAdmin(admin.ModelAdmin):
    list_display = ['shift', 'employee_type', 'count']
    search_fields = ['shift__name']
    list_filter = ['shift__name', 'employee_type']


@admin.register(EmployeePay)
class EmployeePayAdmin(admin.ModelAdmin):
    list_display = ['branch', 'employee_type', 'pay_per_hour', 'overtime_extra_pay_percent']
    list_filter = ['branch']


@admin.register(Machine)
class MachineAdmin(admin.ModelAdmin):
    list_display = ['name', 'branch', 'normal_level', 'metric']
    list_filter = ['branch']


@admin.register(MachineConditionRecord)
class MachineConditionRecordAdmin(admin.ModelAdmin):
    list_display = ['machine', 'recorded_on', 'morning_value', 'afternoon_value', 'evening_value']
    list_filter = ['machine__branch', 'machine__name']