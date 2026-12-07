from rest_framework import serializers
from .models import *
from restaurant.serializers import *
from utils.uploads import validate_image


class PhotoValidationMixin:
    def validate_profile_photo(self, value):
        return validate_image(value) if value else value


class BaseUserSerializer(PhotoValidationMixin, serializers.ModelSerializer):

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation.pop('fcm_token')
        return representation
    class Meta:
        model = BaseUser
        exclude = ('password',)
        read_only_fields = ('id',)


class OwnerProfileSerializer(BaseUserSerializer):
    """An owner's own profile. `restaurant` is read-only: writable, it let an owner
    re-point their account at another tenant's restaurant and take it over."""

    class Meta:
        model = Owner
        exclude = ('password',)
        read_only_fields = ('id', 'restaurant')
        

class EmployeeProfileSerializer(PhotoValidationMixin, serializers.ModelSerializer):
    employee_type = serializers.SerializerMethodField()    
    
    def get_employee_type(self, employee):
        return employee.role.get_employee_type_display()
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation.pop('role')
        representation.pop('branch')
        representation.pop('fcm_token')
        return representation

    class Meta:
        model = Employee
        exclude = ('password', 'salary')
        # Self-service edits may not touch role/branch/employee id: writable, they let
        # any employee promote themselves to manager or move to another tenant.
        read_only_fields = ('id', 'role', 'branch', 'employee_id')


class EmployeeCreateSerializer(serializers.ModelSerializer):
    """Used by managers/owners to add staff; role and branch are set by the view."""

    class Meta:
        model = Employee
        fields = ('id', 'first_name', 'last_name', 'email', 'mobile_number', 'employee_id',
                  'role', 'branch', 'salary')


class EmployeeAvailabilitySerializer(serializers.ModelSerializer):
    employee = BaseUserSerializer()
    day = serializers.SerializerMethodField()

    def get_day(self, availability):
        return availability.get_day_display()
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        if not self.context['request'].user.is_owner:
            representation.pop('employee', None)
        return representation
    
    class Meta:
        model = EmployeeAvailability
        fields = '__all__'