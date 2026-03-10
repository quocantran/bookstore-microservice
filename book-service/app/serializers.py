from rest_framework import serializers
from .models import Book


class BookSerializer(serializers.ModelSerializer):
    """Serializer for Book model with all fields."""
    
    class Meta:
        model = Book
        fields = [
            'id',
            'title',
            'author',
            'description',
            'price',
            'stock',
            'category',
            'isbn',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class BookCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating a new book."""
    
    class Meta:
        model = Book
        fields = [
            'title',
            'author',
            'description',
            'price',
            'stock',
            'category',
            'isbn',
        ]

    def validate_price(self, value):
        """Validate that price is positive."""
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value

    def validate_stock(self, value):
        """Validate that stock is non-negative."""
        if value < 0:
            raise serializers.ValidationError("Stock cannot be negative.")
        return value

    def validate_isbn(self, value):
        """Validate ISBN uniqueness."""
        if Book.objects.filter(isbn=value).exists():
            raise serializers.ValidationError("A book with this ISBN already exists.")
        return value


class BookStockSerializer(serializers.Serializer):
    """Serializer for stock operations."""
    
    stock = serializers.IntegerField(min_value=0)


class BookDecreaseStockSerializer(serializers.Serializer):
    """Serializer for decreasing stock."""
    
    quantity = serializers.IntegerField(min_value=1)
