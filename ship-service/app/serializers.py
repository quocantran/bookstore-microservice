from rest_framework import serializers
from .models import ShippingMethod, Shipment, ShipmentHistory


class ShippingMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShippingMethod
        fields = '__all__'


class ShipmentHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ShipmentHistory
        fields = '__all__'
        read_only_fields = ['shipment', 'created_at']


class ShipmentSerializer(serializers.ModelSerializer):
    history = ShipmentHistorySerializer(many=True, read_only=True)
    shipping_method_name = serializers.CharField(source='shipping_method.name', read_only=True)

    class Meta:
        model = Shipment
        fields = '__all__'
        read_only_fields = ['tracking_number', 'created_at', 'updated_at']


class CreateShipmentSerializer(serializers.ModelSerializer):
    """Serializer for creating a new shipment from order-service"""
    shipping_method_id = serializers.IntegerField(write_only=True, required=False)
    shipping_method_code = serializers.CharField(write_only=True, required=False)
    recipient_name = serializers.CharField(required=False, default='', allow_blank=True)
    recipient_phone = serializers.CharField(required=False, default='', allow_blank=True)
    order_number = serializers.CharField(required=False, default='', allow_blank=True)

    class Meta:
        model = Shipment
        fields = [
            'order_id', 'order_number', 'customer_id',
            'shipping_address', 'recipient_name', 'recipient_phone',
            'shipping_method_id', 'shipping_method_code'
        ]

    def create(self, validated_data):
        shipping_method_id = validated_data.pop('shipping_method_id', None)
        shipping_method_code = validated_data.pop('shipping_method_code', None)
        
        shipping_method = None
        if shipping_method_id:
            try:
                shipping_method = ShippingMethod.objects.get(id=shipping_method_id, is_active=True)
            except ShippingMethod.DoesNotExist:
                pass
        
        if not shipping_method and shipping_method_code:
            shipping_method = ShippingMethod.objects.filter(
                name__iexact=shipping_method_code, is_active=True
            ).first()
        
        if not shipping_method:
            shipping_method = ShippingMethod.objects.filter(is_active=True).first()
        
        if shipping_method:
            validated_data['shipping_method'] = shipping_method
            validated_data['shipping_cost'] = shipping_method.base_cost

        shipment = Shipment.objects.create(**validated_data)
        
        # Create initial history entry
        ShipmentHistory.objects.create(
            shipment=shipment,
            status='PENDING',
            description='Shipment created, awaiting processing'
        )
        
        return shipment


class UpdateShipmentStatusSerializer(serializers.Serializer):
    """Serializer for updating shipment status"""
    status = serializers.ChoiceField(choices=Shipment.STATUS_CHOICES)
    location = serializers.CharField(required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
