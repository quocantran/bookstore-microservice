from rest_framework import serializers
from django.db.models import Avg
from .models import Rating, Comment, CommentReply, HelpfulVote


class RatingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rating
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']


class CommentReplySerializer(serializers.ModelSerializer):
    class Meta:
        model = CommentReply
        fields = '__all__'
        read_only_fields = ['created_at']


class CommentSerializer(serializers.ModelSerializer):
    replies = CommentReplySerializer(many=True, read_only=True)
    rating = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at', 'helpful_count']

    def get_rating(self, obj):
        try:
            rating = Rating.objects.get(book_id=obj.book_id, customer_id=obj.customer_id)
            return rating.rating
        except Rating.DoesNotExist:
            return None


class CreateReviewSerializer(serializers.Serializer):
    """Combined serializer for creating rating + comment"""
    book_id = serializers.IntegerField()
    customer_id = serializers.IntegerField()
    customer_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    content = serializers.CharField(required=False, allow_blank=True)


class BookRatingSummarySerializer(serializers.Serializer):
    """Summary of ratings for a book"""
    book_id = serializers.IntegerField()
    average_rating = serializers.FloatField()
    total_ratings = serializers.IntegerField()
    rating_distribution = serializers.DictField()
    total_comments = serializers.IntegerField()


class HelpfulVoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = HelpfulVote
        fields = '__all__'
        read_only_fields = ['created_at']
