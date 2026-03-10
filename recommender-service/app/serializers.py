from rest_framework import serializers
from .models import ViewEvent, PurchaseEvent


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
    book_id = serializers.IntegerField()
    order_id = serializers.IntegerField()


class RecordViewSerializer(serializers.Serializer):
    book_id = serializers.IntegerField()
    customer_id = serializers.IntegerField(required=False, default=None)
