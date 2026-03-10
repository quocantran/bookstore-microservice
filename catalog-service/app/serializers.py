from rest_framework import serializers
from .models import Category, Publisher


class CategorySerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()
    
    class Meta:
        model = Category
        fields = ['id', 'name', 'description', 'parent', 'is_active', 'children', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_children(self, obj):
        children = obj.children.filter(is_active=True)
        return CategorySerializer(children, many=True).data


class CategoryCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['name', 'description', 'parent', 'is_active']


class PublisherSerializer(serializers.ModelSerializer):
    class Meta:
        model = Publisher
        fields = ['id', 'name', 'address', 'phone', 'email', 'website', 'created_at']
        read_only_fields = ['id', 'created_at']


class PublisherCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Publisher
        fields = ['name', 'address', 'phone', 'email', 'website']
