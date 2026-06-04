from rest_framework import serializers
from .models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ['id', 'product_id', 'product_name', 'product_price', 'product_image', 'quantity', 'subtotal']
        read_only_fields = ['id', 'subtotal']


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'customer_id', 'status', 'total_amount',
            'shipping_address', 'recipient_name', 'recipient_phone',
            'shipping_method', 'shipping_cost',
            'payment_method', 'tracking_number',
            'notes', 'items', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'order_number', 'created_at', 'updated_at']


class CreateOrderSerializer(serializers.Serializer):
    """Serializer for creating an order from cart."""
    customer_id = serializers.IntegerField()
    shipping_address = serializers.CharField()
    shipping_method = serializers.CharField(default='STANDARD')
    payment_method = serializers.CharField(default='COD')
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    recipient_name = serializers.CharField(required=False, allow_blank=True, default='')
    recipient_phone = serializers.CharField(required=False, allow_blank=True, default='')


class UpdateOrderStatusSerializer(serializers.Serializer):
    STATUS_CHOICES = ['PENDING', 'APPROVED', 'SHIPPING', 'DELIVERED', 'PAID', 'CANCELLED']
    status = serializers.ChoiceField(choices=STATUS_CHOICES)
