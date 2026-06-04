from rest_framework import serializers
from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = [
            'id', 'product_id', 'customer_id', 'customer_name',
            'rating', 'title', 'content',
            'is_verified_purchase', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ReviewSummarySerializer(serializers.Serializer):
    """Aggregated rating summary for a single product."""
    product_id          = serializers.IntegerField()
    average_rating      = serializers.FloatField()
    total_reviews       = serializers.IntegerField()
    rating_distribution = serializers.DictField(child=serializers.IntegerField())
