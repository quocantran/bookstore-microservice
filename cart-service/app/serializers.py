from rest_framework import serializers
from .models import Cart, CartItem


class CartItemSerializer(serializers.ModelSerializer):
    book_info = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()
    
    class Meta:
        model = CartItem
        fields = ['id', 'cart', 'book_id', 'quantity', 'book_info', 'subtotal', 'added_at', 'updated_at']
        read_only_fields = ['id', 'added_at', 'updated_at', 'book_info', 'subtotal']
    
    def get_book_info(self, obj):
        # This will be populated by the view
        return getattr(obj, 'book_info', None)
    
    def get_subtotal(self, obj):
        book_info = getattr(obj, 'book_info', None)
        if book_info and 'price' in book_info:
            return float(book_info['price']) * obj.quantity
        return 0


class CartItemCreateSerializer(serializers.Serializer):
    book_id = serializers.IntegerField()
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
            book_info = getattr(item, 'book_info', None)
            if book_info and 'price' in book_info:
                total += float(book_info['price']) * item.quantity
        return total


class CartCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cart
        fields = ['customer_id']
