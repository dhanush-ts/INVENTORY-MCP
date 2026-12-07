from django.db.models.signals import post_save, post_delete
from django.db import models
from utils.choices import Choice
from django.dispatch import receiver
from datetime import timedelta
from utils.notification_helper import NotificationHelper


class Schedule(models.Model):
    shift = models.ForeignKey('restaurant.Shift', on_delete=models.CASCADE)
    employee = models.ForeignKey('user_manager.Employee', on_delete=models.CASCADE)
    assigned_on = models.DateField()
    punch_in = models.TimeField(null=True, blank=True)
    punch_out = models.TimeField(null=True, blank=True)
    is_cancelled = models.BooleanField(default=False)

    class Meta:
        unique_together = ('shift', 'assigned_on', 'employee', 'is_cancelled')    

    def __str__(self):
        return f"{self.shift.name} - {self.employee} - {self.assigned_on}"
    

class ScheduleCancelRequest(models.Model):
    schedule = models.ForeignKey(Schedule, on_delete=models.CASCADE)
    reason = models.TextField()
    is_approved = models.BooleanField(null=True, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if self.is_approved and not self.schedule.is_cancelled:
            self.schedule.is_cancelled = True
            self.schedule.save()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.schedule} - {self.is_approved} - {self.requested_at}"
    

class ScheduleRequest(models.Model):
    shift = models.ForeignKey('restaurant.Shift', on_delete=models.CASCADE)
    employee_type = models.PositiveSmallIntegerField(choices=Choice.employee_type_choices)
    date = models.DateField()
    assigned_employee = models.ForeignKey('user_manager.Employee', on_delete=models.CASCADE, null=True, blank=True)

    def save(self, *args, **kwargs):
        if self.assigned_employee:
            Schedule.objects.get_or_create(
                shift=self.shift,
                employee=self.assigned_employee,
                assigned_on=self.date,
            )
        return super().save(*args, **kwargs)
    
    
    def is_eligible(self, user):
        three_days_ago = self.date - timedelta(days=3)
        consecutive_days = [
            three_days_ago,
            three_days_ago + timedelta(days=1),
            three_days_ago + timedelta(days=2),
        ]
        already_scheduled = Schedule.objects.filter(
            shift=self.shift,
            assigned_on=self.date,
            employee=user,
            is_cancelled=False
        ).exists()
        worked_continuously = all(
            Schedule.objects.filter(
                assigned_on=day,
                employee=user,
                is_cancelled=False
            ).exists()
            for day in consecutive_days
        )
        return not (already_scheduled or worked_continuously)


    def __str__(self):
        return f"{self.shift} - {self.get_employee_type_display()}"
    


#  NOTIFICATIONS -----------------------------------------------------------------

@receiver([post_save, post_delete], sender=Schedule)
def send_schedule_notifications(sender, instance, created=None, **kwargs):
    NotificationHelper.send_schedule_notification(sender, instance, created, **kwargs)


@receiver(post_save, sender=ScheduleCancelRequest)
def send_cancel_notificaions(sender, instance: ScheduleCancelRequest, created, **kwargs):
    NotificationHelper.send_cancel_notificaions(sender, instance, created, **kwargs)
        

@receiver(post_save, sender=ScheduleRequest)
def send_schedule_request_notification(sender, instance: ScheduleRequest, created, **kwargs):
    NotificationHelper.send_schedule_request_notification(sender, instance, created, **kwargs)