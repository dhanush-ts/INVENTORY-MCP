from rest_framework import serializers
from .models import *
from user_manager.models import Owner
from datetime import datetime, timedelta

class RestaurantWithOwnerSerializer(serializers.ModelSerializer):
    owner = serializers.SerializerMethodField()
    
    class Meta:
        model = Restaurant
        exclude = ('id', )

    def get_owner(self, obj):
        from user_manager.serializers import BaseUserSerializer
        return BaseUserSerializer(Owner.objects.get(restaurant=obj)).data
    

class RestaurantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Restaurant
        exclude = ('id', )


class BranchOnlySerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        exclude = ('restaurant',)

class BranchSerializer(serializers.ModelSerializer):
    restaurant = RestaurantSerializer()
    class Meta:
        model = Branch
        fields = '__all__'


class ShiftSerializer(serializers.ModelSerializer):
    branch = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.all(), write_only=True)
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['day'] = instance.get_day_display()
        return representation
    
    def validate(self, data):
        start_time = data.get('start_time')
        end_time = data.get('end_time')
        if start_time and end_time:
            min_end_time = (datetime.combine(datetime.min, start_time) + timedelta(hours=8)).time()
            if end_time < min_end_time:
                raise serializers.ValidationError("The end time must be at least 8 hours after the start time.")
        
        shift_id = self.instance.id if self.instance else None
        day = data.get('day')
        branch = data.get('branch')
        overlapping_shifts = Shift.objects.filter(
            branch=branch,
            day=day,
            start_time__lt=end_time,
            end_time__gt=start_time
        ).exclude(id=shift_id)

        if overlapping_shifts.exists():
            raise serializers.ValidationError("The shift overlaps with another existing shift.")

        return data


    class Meta:
        model = Shift
        fields = '__all__'

class EmployeeRequirementSerializer(serializers.ModelSerializer):
    employee_type = serializers.SerializerMethodField()

    def get_employee_type(self, obj):
        return obj.get_employee_type_display()

    class Meta:
        model = EmployeeRequirement
        exclude = ['shift']
        read_only_fields = ['employee_type']


class EmployeePaySerializer(serializers.ModelSerializer):
    employee_type = serializers.SerializerMethodField()

    def get_employee_type(self, obj):
        return obj.get_employee_type_display()
    
    class Meta:
        model = EmployeePay
        exclude = ['branch']
        read_only_fields = ['employee_type']


class MachineSerializer(serializers.ModelSerializer):
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['metric'] = instance.get_metric_display()
        representation.pop('branch')
        return representation

    class Meta:
        model = Machine 
        fields = '__all__'

class MachineConditionRecordSerializer(serializers.ModelSerializer):

    machine = MachineSerializer()

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        if self.context.get('no_machine'):
            representation.pop('machine')
        return representation
    class Meta:
        model = MachineConditionRecord
        fields = '__all__'