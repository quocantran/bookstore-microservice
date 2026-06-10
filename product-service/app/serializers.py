from rest_framework import serializers
from .models import Category, Product, Book, Electronics, Fashion


class CategorySerializer(serializers.ModelSerializer):
    """Serializer for Category model."""

    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'domain', 'description', 'parent', 'is_active', 'children', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_children(self, obj):
        children = obj.children.filter(is_active=True)
        return CategorySerializer(children, many=True).data if children.exists() else []


class CategoryCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['name', 'domain', 'description', 'parent', 'is_active']


class BookDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = ['author', 'publisher', 'isbn', 'pages', 'language']


class ElectronicsDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Electronics
        fields = ['brand', 'warranty', 'model_number', 'specs']


class FashionDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fashion
        fields = ['size', 'color', 'material', 'gender']


class ProductSerializer(serializers.ModelSerializer):
    """Serializer for Product model with domain-specific details."""

    category_name = serializers.CharField(source='category.name', read_only=True)
    domain = serializers.CharField(source='category.domain', read_only=True)
    book_detail = BookDetailSerializer(read_only=True)
    electronics_detail = ElectronicsDetailSerializer(read_only=True)
    fashion_detail = FashionDetailSerializer(read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'description', 'price', 'stock', 'image_url',
            'category', 'category_name', 'domain', 'is_active',
            'book_detail', 'electronics_detail', 'fashion_detail',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ProductCreateSerializer(serializers.Serializer):
    """Serializer for creating a product with domain-specific details."""

    # Base product fields
    name = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, default='', allow_blank=True)
    price = serializers.FloatField(min_value=0)
    stock = serializers.IntegerField(min_value=0, default=0)
    image_url = serializers.CharField(required=False, allow_blank=True, default='')
    category_id = serializers.IntegerField()

    # Book fields (optional)
    author = serializers.CharField(max_length=255, required=False, allow_blank=True)
    publisher = serializers.CharField(max_length=255, required=False, default='', allow_blank=True)
    isbn = serializers.CharField(max_length=20, required=False, allow_blank=True)
    pages = serializers.IntegerField(required=False, allow_null=True)
    language = serializers.CharField(max_length=50, required=False, default='Vietnamese', allow_blank=True)

    # Electronics fields (optional)
    brand = serializers.CharField(max_length=100, required=False, allow_blank=True)
    warranty = serializers.IntegerField(required=False, allow_null=True)
    model_number = serializers.CharField(max_length=100, required=False, default='', allow_blank=True)
    specs = serializers.JSONField(required=False, default=dict)

    # Fashion fields (optional)
    size = serializers.CharField(max_length=10, required=False, default='M', allow_blank=True)
    color = serializers.CharField(max_length=50, required=False, allow_blank=True)
    material = serializers.CharField(max_length=100, required=False, default='', allow_blank=True)
    gender = serializers.CharField(max_length=10, required=False, default='U', allow_blank=True)

    def validate_category_id(self, value):
        try:
            Category.objects.get(pk=value)
        except Category.DoesNotExist:
            raise serializers.ValidationError("Category not found.")
        return value

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value

    def create(self, validated_data):
        category = Category.objects.get(pk=validated_data['category_id'])
        domain = category.domain

        product = Product.objects.create(
            name=validated_data['name'],
            description=validated_data.get('description', ''),
            price=validated_data['price'],
            stock=validated_data.get('stock', 0),
            image_url=validated_data.get('image_url', ''),
            category=category,
        )

        if domain == 'BOOK':
            Book.objects.create(
                product=product,
                author=validated_data.get('author', ''),
                publisher=validated_data.get('publisher', ''),
                isbn=validated_data.get('isbn', ''),
                pages=validated_data.get('pages'),
                language=validated_data.get('language', 'Vietnamese'),
            )
        elif domain == 'ELECTRONICS':
            Electronics.objects.create(
                product=product,
                brand=validated_data.get('brand', ''),
                warranty=validated_data.get('warranty', 12),
                model_number=validated_data.get('model_number', ''),
                specs=validated_data.get('specs', {}),
            )
        elif domain == 'FASHION':
            Fashion.objects.create(
                product=product,
                size=validated_data.get('size', 'M'),
                color=validated_data.get('color', ''),
                material=validated_data.get('material', ''),
                gender=validated_data.get('gender', 'U'),
            )

        return product


class ProductStockSerializer(serializers.Serializer):
    """Serializer for stock operations."""
    stock = serializers.IntegerField(min_value=0)


class ProductDecreaseStockSerializer(serializers.Serializer):
    """Serializer for decreasing stock."""
    quantity = serializers.IntegerField(min_value=1)
