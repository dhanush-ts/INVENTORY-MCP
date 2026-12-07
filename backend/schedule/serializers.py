from rest_framework import serializers

from user_manager.serializers import EmployeeProfileSerializer
from .models import *
from restaurant.serializers import ShiftSerializer


class ScheduleSerializer(serializers.ModelSerializer):
    shift = ShiftSerializer()
    
    class Meta:
        model = Schedule
        exclude = ('employee', 'assigned_on', 'is_cancelled')


class ScheduleSummarySerializer(serializers.ModelSerializer):
    shift = ShiftSerializer()
    employee = EmployeeProfileSerializer()

    class Meta:
        model = Schedule
        exclude = ('is_cancelled', 'punch_in', 'punch_out')


class ScheduleCancelRequestSerializer(serializers.ModelSerializer):

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['schedule'] = ScheduleSummarySerializer(instance.schedule, context=self.context).data
        return representation

    class Meta:
        model = ScheduleCancelRequest
        fields = '__all__'


class ScheduleRequestSerializer(serializers.ModelSerializer):
    shift = ShiftSerializer()
    is_filled = serializers.SerializerMethodField(read_only=True)
    is_eligible = serializers.SerializerMethodField(read_only=True)
    is_you = serializers.SerializerMethodField(read_only=True)

    def get_is_filled(self, instance):
        return instance.assigned_employee!=None
    
    def get_is_eligible(self, instance):
        return instance.is_eligible(self.context['request'].user)
    
    def get_is_you(self, instance):
        return instance.assigned_employee==self.context['request'].user

    class Meta:
        model = ScheduleRequest
        exclude = ('assigned_employee', 'employee_type')