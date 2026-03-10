from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from django.conf import settings
import requests
import logging

from .models import PaymentMethod, Payment, Refund
from .serializers import (
    PaymentMethodSerializer, PaymentSerializer, ProcessPaymentSerializer,
    RefundSerializer, RefundRequestSerializer
)

logger = logging.getLogger(__name__)


class PaymentMethodViewSet(viewsets.ModelViewSet):
    """ViewSet for payment methods management"""
    queryset = PaymentMethod.objects.all()
    serializer_class = PaymentMethodSerializer
    
    @action(detail=False, methods=['get'])
    def active(self, request):
        """Get only active payment methods"""
        methods = self.queryset.filter(is_active=True)
        serializer = self.get_serializer(methods, many=True)
        return Response(serializer.data)


class PaymentViewSet(viewsets.ModelViewSet):
    """ViewSet for payment transactions"""
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # Filter by customer_id
        customer_id = self.request.query_params.get('customer_id')
        if customer_id:
            queryset = queryset.filter(customer_id=customer_id)
        
        # Filter by order_id
        order_id = self.request.query_params.get('order_id')
        if order_id:
            queryset = queryset.filter(order_id=order_id)
        
        # Filter by status
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        return queryset
    
    @action(detail=True, methods=['get'])
    def by_transaction(self, request, pk=None):
        """Get payment by transaction ID"""
        try:
            payment = Payment.objects.get(transaction_id=pk)
            serializer = self.get_serializer(payment)
            return Response(serializer.data)
        except Payment.DoesNotExist:
            return Response(
                {"error": "Payment not found"},
                status=status.HTTP_404_NOT_FOUND
            )


class ProcessPaymentView(APIView):
    """Process a new payment"""
    
    def post(self, request):
        serializer = ProcessPaymentSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        # Get payment method
        payment_method = PaymentMethod.objects.get(code=data['payment_method_code'])
        
        # Calculate processing fee
        processing_fee = (
            (data['amount'] * payment_method.processing_fee_percent / 100) +
            payment_method.processing_fee_fixed
        )
        
        # Create payment record
        payment = Payment.objects.create(
            order_id=data['order_id'],
            customer_id=data['customer_id'],
            payment_method=payment_method,
            amount=data['amount'],
            processing_fee=processing_fee,
            total_amount=data['amount'] + processing_fee,
            status='processing'
        )
        
        # Simulate payment processing
        try:
            # In production, integrate with actual payment gateway
            success = self._process_payment_gateway(data, payment_method)
            
            if success:
                payment.status = 'completed'
                payment.completed_at = timezone.now()
                
                # Extract card info if provided
                if data.get('card_number'):
                    payment.card_last_four = data['card_number'][-4:]
                    # Determine card brand
                    first_digit = data['card_number'][0]
                    payment.card_brand = {
                        '4': 'Visa',
                        '5': 'Mastercard',
                        '3': 'American Express',
                        '6': 'Discover'
                    }.get(first_digit, 'Unknown')
                
                payment.save()
                
                # Notify order service
                self._notify_order_service(payment)
                
                return Response({
                    "success": True,
                    "message": "Payment processed successfully",
                    "transaction_id": payment.transaction_id,
                    "status": payment.status,
                    "total_amount": str(payment.total_amount)
                })
            else:
                payment.status = 'failed'
                payment.error_code = 'DECLINED'
                payment.error_message = 'Payment was declined'
                payment.save()
                
                return Response({
                    "success": False,
                    "message": "Payment failed",
                    "error": "Payment was declined"
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            payment.status = 'failed'
            payment.error_code = 'SYSTEM_ERROR'
            payment.error_message = str(e)
            payment.save()
            
            return Response({
                "success": False,
                "message": "Payment processing error",
                "error": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def _process_payment_gateway(self, data, payment_method):
        """
        Simulate payment gateway processing
        In production, replace with actual gateway integration
        """
        # COD always succeeds
        if payment_method.code == 'cod':
            return True
        
        # Simulate card validation (always success for demo)
        return True
    
    def _notify_order_service(self, payment):
        """Notify order service of payment completion"""
        try:
            order_service_url = getattr(settings, 'ORDER_SERVICE_URL', 'http://order-service:8007')
            response = requests.post(
                f"{order_service_url}/api/orders/{payment.order_id}/payment-completed/",
                json={
                    "transaction_id": payment.transaction_id,
                    "status": payment.status,
                    "amount": str(payment.total_amount)
                },
                timeout=5
            )
            logger.info(f"Order service notified: {response.status_code}")
        except Exception as e:
            logger.warning(f"Failed to notify order service: {e}")


class RefundViewSet(viewsets.ModelViewSet):
    """ViewSet for refunds"""
    queryset = Refund.objects.all()
    serializer_class = RefundSerializer


class RequestRefundView(APIView):
    """Request a refund for a payment"""
    
    def post(self, request):
        serializer = RefundRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        payment = Payment.objects.get(transaction_id=data['transaction_id'])
        
        # Create refund record
        refund = Refund.objects.create(
            payment=payment,
            amount=data['amount'],
            reason=data['reason'],
            status='processing'
        )
        
        # Process refund (simulate)
        try:
            refund.status = 'completed'
            refund.completed_at = timezone.now()
            refund.save()
            
            # Check if fully refunded
            total_refunded = sum(r.amount for r in payment.refunds.filter(status='completed'))
            if total_refunded >= payment.amount:
                payment.status = 'refunded'
                payment.save()
            
            return Response({
                "success": True,
                "message": "Refund processed successfully",
                "refund_id": refund.refund_id,
                "status": refund.status
            })
            
        except Exception as e:
            refund.status = 'failed'
            refund.save()
            
            return Response({
                "success": False,
                "message": "Refund processing error",
                "error": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PaymentStatusView(APIView):
    """Check payment status"""
    
    def get(self, request, transaction_id):
        try:
            payment = Payment.objects.get(transaction_id=transaction_id)
            return Response({
                "transaction_id": payment.transaction_id,
                "order_id": payment.order_id,
                "status": payment.status,
                "amount": str(payment.amount),
                "total_amount": str(payment.total_amount),
                "payment_method": payment.payment_method.name,
                "created_at": payment.created_at,
                "completed_at": payment.completed_at
            })
        except Payment.DoesNotExist:
            return Response(
                {"error": "Payment not found"},
                status=status.HTTP_404_NOT_FOUND
            )


class OrderPaymentHistoryView(APIView):
    """Get payment history for an order"""
    
    def get(self, request, order_id):
        payments = Payment.objects.filter(order_id=order_id)
        serializer = PaymentSerializer(payments, many=True)
        return Response({
            "order_id": order_id,
            "payments": serializer.data,
            "total_paid": sum(
                float(p.total_amount) for p in payments.filter(status='completed')
            )
        })


class CustomerPaymentsView(APIView):
    """Get all payments for a customer"""
    
    def get(self, request, customer_id):
        payments = Payment.objects.filter(customer_id=customer_id)
        serializer = PaymentSerializer(payments, many=True)
        return Response({
            "customer_id": customer_id,
            "payments": serializer.data,
            "total_payments": payments.count()
        })
