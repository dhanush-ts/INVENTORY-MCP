from django.contrib import admin
from .models import * 


@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):
    list_display = ['shift_detail', 'employee', 'assigned_on', 'is_cancelled']
    search_fields = ['shift__name', 'employee__employee_id', 'employee__email']
    list_filter = ['employee__employee_id', 'shift__name']

    def shift_detail(self, instance):
        return f"{instance.shift.name} ({instance.shift.branch}) - {instance.shift.get_day_display()}"


@admin.register(ScheduleCancelRequest)
class ScheduleCancelRequest(admin.ModelAdmin):
    list_display = ['schedule', 'is_approved', 'requested_at']
    list_filter = ['is_approved', 'schedule__assigned_on']


@admin.register(ScheduleRequest)
class ScheduleRequestAdmin(admin.ModelAdmin):
    list_display = ['shift', 'employee_type', 'date', 'assigned_employee']
    list_filter = ['employee_type', 'date']