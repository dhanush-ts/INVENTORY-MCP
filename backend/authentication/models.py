from django.db import models
from utils.choices import Choice

class Permission(models.Model):
    functionality = models.PositiveSmallIntegerField(choices=Choice.functionality_choices)
    type = models.PositiveSmallIntegerField(choices=Choice.permission_choices)

    class Meta:
        unique_together = ('functionality', 'type')

    def __str__(self):
        return f"{self.get_functionality_display().replace('_', ' ')}: {self.get_type_display()}"


class Role(models.Model):
    employee_type = models.PositiveSmallIntegerField(choices=Choice.employee_type_choices) 
    permissions = models.ManyToManyField(Permission, related_name="roles")

    def __str__(self):
        return self.get_employee_type_display()