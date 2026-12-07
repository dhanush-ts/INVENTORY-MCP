from rest_framework import serializers
from .models import *

class RawMaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = RawMaterial
        fields = '__all__'

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['quantity_metric'] = instance.get_quantity_metric_display()
        representation['usage_metric'] = instance.get_usage_metric_display()
        representation.pop('branch')
        return representation
    

class StageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stage
        exclude = ('branch',)
        

class QRCodeSerializer(serializers.ModelSerializer):
    raw_material = RawMaterialSerializer()
    scanned_by = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = QRCode
        exclude = ('image',)
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['condition'] = instance.get_condition_display()
        if instance.stage:
            representation['stage'] = instance.stage.stage
        return representation
    
    def get_scanned_by(self, qrcode):
        scanner = qrcode.scanned_by
        if scanner:
            return f"{scanner.first_name} {scanner.last_name}"
        return None


class QRCodeUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = QRCode
        exclude = ['image', 'id']
