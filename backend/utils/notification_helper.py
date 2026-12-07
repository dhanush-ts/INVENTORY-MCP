from django.db.models.signals import post_delete, post_save
from .notification import *
from .types import EmployeeType


class NotificationHelper:
    @staticmethod
    def send_notification_regarding_machine_condition(instance):
        """Alert the branch's managers when the latest reading is outside the safe band."""
        from user_manager.models import Employee  # local: avoids a circular import
        try:
            machine = instance.machine
            # newest reading first; readings not taken yet are None (was compared to int and crashed)
            for when, value in (("evening", instance.evening_value), ("afternoon", instance.afternoon_value),
                                ("morning", instance.morning_value)):
                if value is None:
                    continue
                if value > machine.upper_bound or value < machine.lower_bound:
                    users = Employee.objects.filter(branch=machine.branch, role__employee_type=EmployeeType.MANAGER)
                    Notification.send_multicast_push_notification(
                        users,
                        "Machine needs attention!!",
                        f"Machine- {machine.name} recorded abnormal value this {when} ({value})",
                    )
                break  # only the latest reading matters
        except Exception as e:
            print("failed to send notification:", e)

    @staticmethod
    def send_schedule_notification(sender, instance, created, **kwargs):
        from user_manager.models import Employee, Owner  # local: avoids a circular import
        try:
            if kwargs.get('signal') == post_save:
                if created:
                    Notification.send_push_notification(
                            user=instance.employee, 
                            title=f"Schedule assigned on {instance.assigned_on}", 
                            body=f"Shift: {str(instance.shift)}"
                        )
                else:
                    if instance.punch_in or instance.punch_out:
                        Notification.send_push_notification(
                                user=instance.employee, 
                                title=f"Punch {'Out' if instance.punch_out else 'In'} done on {instance.assigned_on}", 
                                body=f"Shift: {str(instance.shift)}"
                            )
                    else:
                        Notification.send_push_notification(
                                user=instance.employee, 
                                title=f"Schedule updated on {instance.assigned_on}", 
                                body=f"Shift: {str(instance.shift)}"
                            )
            elif kwargs.get('signal') == post_delete:
                Notification.send_push_notification(
                        user=instance.employee, 
                        title=f"Schedule cancelled on {instance.assigned_on}", 
                        body=f"Shift: {str(instance.shift)}"
                    )
        except Exception as e:
            print(e)

    @staticmethod
    def send_cancel_notificaions(sender, instance, created, **kwargs):
        from user_manager.models import Employee, Owner  # local: avoids a circular import
        try:
            if created:
                is_manager = instance.schedule.employee.role.employee_type == EmployeeType.MANAGER
                branch = instance.schedule.employee.branch
                if is_manager:
                    user = Owner.objects.get(restaurant__branch=branch)
                    Notification.send_push_notification(
                            user=user, 
                            title="Schedule cancel request", 
                            body=f"Shift: {instance.schedule.shift} - {instance.schedule.assigned_on} \n Employee: {str(instance.schedule.employee)} \n Branch: {str(branch)}"
                        )
                else:
                    users = Employee.objects.filter(branch=branch, role__employee_type=EmployeeType.MANAGER)
                    Notification.send_multicast_push_notification(
                            queryset=users, 
                            title="Schedule cancel request", 
                            body=f"Shift: {instance.schedule.shift} - {instance.schedule.assigned_on} \n Employee: {str(instance.schedule.employee)}"
                        )
            else:
                Notification.send_push_notification(
                        user=instance.schedule.employee,
                        title=f"Your schedule cancel request has been {'rejected' if not instance.is_approved else 'approved'}",
                        body=f"{instance.schedule.shift} - {instance.schedule.assigned_on}"
                    )
        except Exception as e:
            print(e)    

    @staticmethod
    def send_schedule_request_notification(sender, instance, created, **kwargs):
        from user_manager.models import Employee, Owner  # local: avoids a circular import
        try:
            if created:
                shift = instance.shift
                from schedule.models import Schedule
                busy = Schedule.objects.filter(
                    shift=instance.shift, assigned_on=instance.date, is_cancelled=False
                ).values_list('employee', flat=True)
                # only colleagues at the same branch, never another tenant's staff
                employees = Employee.objects.filter(
                    branch=instance.shift.branch, role__employee_type=instance.employee_type
                ).exclude(id__in=busy)
                Notification.send_multicast_push_notification(
                        queryset=employees, 
                        title=f"Schedule request on {instance.date}",
                        body=str(shift)
                    )
        except Exception as e:
            print(e)