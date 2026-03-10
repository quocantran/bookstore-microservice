from rest_framework import serializers
from .models import PaymentMethod, Payment, Refund


class PaymentMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentMethod
        fields = '__all__'


class PaymentSerializer(serializers.ModelSerializer):
    payment_method_name = serializers.CharField(source='payment_method.name', read_only=True)
    payment_method_code = serializers.CharField(source='payment_method.code', read_only=True)
    
    class Meta:
        model = Payment
        fields = '__all__'
        read_only_fields = ['transaction_id', 'processing_fee', 'total_amount', 
                           'completed_at', 'error_code', 'error_message']


class ProcessPaymentSerializer(serializers.Serializer):
    """Serializer for processing a payment"""
    order_id = serializers.IntegerField()
    customer_id = serializers.IntegerField()
    payment_method_code = serializers.CharField(max_length=50)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    card_number = serializers.CharField(max_length=20, required=False, write_only=True)
    card_expiry = serializers.CharField(max_length=7, required=False, write_only=True)
    card_cvv = serializers.CharField(max_length=4, required=False, write_only=True)
    
    def validate_payment_method_code(self, value):
        try:
            PaymentMethod.objects.get(code=value, is_active=True)
        except PaymentMethod.DoesNotExist:
            raise serializers.ValidationError("Invalid or inactive payment method")
        return value


class RefundSerializer(serializers.ModelSerializer):
    payment_transaction_id = serializers.CharField(source='payment.transaction_id', read_only=True)
    
    class Meta:
        model = Refund
        fields = '__all__'
        read_only_fields = ['refund_id', 'completed_at']


class RefundRequestSerializer(serializers.Serializer):
    """Serializer for requesting a refund"""
    transaction_id = serializers.CharField(max_length=100)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    reason = serializers.CharField()
    
    def validate_transaction_id(self, value):
        try:
            payment = Payment.objects.get(transaction_id=value)
            if payment.status != 'completed':
                raise serializers.ValidationError("Can only refund completed payments")
        except Payment.DoesNotExist:
            raise serializers.ValidationError("Payment not found")
        return value
    
    def validate(self, data):
        payment = Payment.objects.get(transaction_id=data['transaction_id'])
        total_refunded = sum(r.amount for r in payment.refunds.filter(status='completed'))
        remaining = payment.amount - total_refunded
        if data['amount'] > remaining:
            raise serializers.ValidationError(
                f"Refund amount exceeds remaining balance ({remaining})"
            )
        return data
