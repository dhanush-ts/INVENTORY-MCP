from django.contrib import admin
from .models import *

@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    ordering = ['functionality', 'type']


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    # two-pane, searchable picker: roles are composed from permissions here, live
    filter_horizontal = ['permissions']
    list_display = ['__str__', 'permission_count']

    @admin.display(description='permissions')
    def permission_count(self, role):
        return role.permissions.count()
