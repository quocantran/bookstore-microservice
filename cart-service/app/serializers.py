from rest_framework import serializers
from .models import Cart, CartItem


class CartItemSerializer(serializers.ModelSerializer):
    product_info = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = ['id', 'cart', 'product_id', 'quantity', 'product_info', 'subtotal', 'added_at', 'updated_at']
        read_only_fields = ['id', 'added_at', 'updated_at', 'product_info', 'subtotal']

    def get_product_info(self, obj):
        return getattr(obj, 'product_info', None)

    def get_subtotal(self, obj):
        product_info = getattr(obj, 'product_info', None)
        if product_info and 'price' in product_info:
            return float(product_info['price']) * obj.quantity
        return 0


class CartItemCreateSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)


class CartItemUpdateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_items = serializers.IntegerField(read_only=True)
    total_quantity = serializers.IntegerField(read_only=True)
    total_amount = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ['id', 'customer_id', 'items', 'total_items', 'total_quantity', 'total_amount', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_total_amount(self, obj):
        total = 0
        for item in obj.items.all():
            product_info = getattr(item, 'product_info', None)
            if product_info and 'price' in product_info:
                total += float(product_info['price']) * item.quantity
        return total


class CartCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cart
        fields = ['customer_id']
