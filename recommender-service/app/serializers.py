from rest_framework import serializers
from .models import ViewEvent, PurchaseEvent, UserBehavior, ChatMessage


class ViewEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = ViewEvent
        fields = '__all__'


class PurchaseEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseEvent
        fields = '__all__'


class RecordPurchaseSerializer(serializers.Serializer):
    customer_id = serializers.IntegerField()
    product_id = serializers.IntegerField()
    order_id = serializers.IntegerField()


class RecordViewSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    customer_id = serializers.IntegerField(required=False, default=None)


class UserBehaviorSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserBehavior
        fields = '__all__'


class RecordBehaviorSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    product_id = serializers.IntegerField()
    action = serializers.ChoiceField(choices=['view', 'click', 'search', 'add_to_cart', 'purchase'])


class ChatRequestSerializer(serializers.Serializer):
    query = serializers.CharField(max_length=500, required=False, allow_blank=False)
    message = serializers.CharField(max_length=500, required=False, allow_blank=False, write_only=True)
    session_id = serializers.CharField(max_length=64, required=False, allow_null=True, allow_blank=True, default=None)
    user_id = serializers.IntegerField(required=False, default=None)

    def validate(self, attrs):
        query = (attrs.get('query') or attrs.get('message') or '').strip()
        if not query:
            raise serializers.ValidationError({'query': ['This field is required.']})

        attrs['query'] = query
        attrs.pop('message', None)

        session_id = attrs.get('session_id')
        if session_id in ('', None):
            attrs['session_id'] = None

        return attrs


class ChatResponseSerializer(serializers.Serializer):
    response = serializers.CharField()
    session_id = serializers.CharField()
    products = serializers.ListField(child=serializers.DictField(), required=False)


class HybridRecommendRequestSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=False, default=None)
    product_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False, default=[]
    )
    query = serializers.CharField(max_length=200, required=False, default=None)
    limit = serializers.IntegerField(required=False, default=10)
