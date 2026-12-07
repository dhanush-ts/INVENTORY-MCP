from django.contrib import admin
from .models import *

@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    ordering = ['functionality', 'type']

admin.site.register(Role)