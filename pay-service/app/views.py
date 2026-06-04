"""
pay-service views — simplified for COD flow.

Endpoints:
  POST   /api/payments/              → Create payment (called by order-service on order creation)
  GET    /api/payments/order/<id>/   → Get payment by order_id
  PUT    /api/payments/<id>/confirm/ → Confirm payment (SUCCESS) — user clicks "Thanh toán"
  PUT    /api/payments/<id>/fail/    → Fail payment (FAILED) — user clicks "Hủy thanh toán"

Note: With CDC, payment creation is handled by Kafka consumer (ORDER_CREATED event).
The REST endpoints below still work for direct API calls.
"""
import sys
import os

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from django.utils import timezone

from .models import Payment
from .serializers import PaymentSerializer, CreatePaymentSerializer

# Thêm shared_kafka vào path (project root)
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
from shared_kafka.outbox_service import create_outbox_event
from shared_kafka.event_types import AggregateTypes, EventTypes


class CreatePaymentView(APIView):
    """POST: Create a PENDING payment record for an order."""

    def post(self, request):
        serializer = CreatePaymentSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({'success': False, 'errors': serializer.errors},
                            status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        payment = Payment.objects.create(
            order_id=data['order_id'],
            customer_id=data['customer_id'],
            method=data.get('method', 'COD'),
            amount=data['amount'],
            status='PENDING',
        )
        return Response({
            'success': True,
            'payment': PaymentSerializer(payment).data,
        }, status=status.HTTP_201_CREATED)


class PaymentByOrderView(APIView):
    """GET: Retrieve payment info for a given order_id."""

    def get(self, request, order_id):
        try:
            payment = Payment.objects.get(order_id=order_id)
            return Response({
                'success': True,
                'payment': PaymentSerializer(payment).data,
            })
        except Payment.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Payment not found for this order',
            }, status=status.HTTP_404_NOT_FOUND)


class ConfirmPaymentView(APIView):
    """PUT: Mark payment as SUCCESS (user confirms COD received)."""

    def put(self, request, pk):
        try:
            payment = Payment.objects.get(pk=pk)
        except Payment.DoesNotExist:
            return Response({'success': False, 'message': 'Payment not found'},
                            status=status.HTTP_404_NOT_FOUND)

        if payment.status != 'PENDING':
            return Response({'success': False, 'message': f'Cannot confirm payment in {payment.status} status'},
                            status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            payment.status = 'SUCCESS'
            payment.paid_at = timezone.now()
            payment.save()

            # Ghi outbox event PAYMENT_PROCESSED
            # Order-service sẽ nhận event này và cập nhật order status → PAID
            create_outbox_event(
                aggregate_type=AggregateTypes.PAYMENT,
                aggregate_id=str(payment.id),
                event_type=EventTypes.PAYMENT_PROCESSED,
                payload={
                    'payment_id': payment.id,
                    'transaction_id': payment.transaction_id,
                    'order_id': payment.order_id,
                    'customer_id': payment.customer_id,
                    'amount': str(payment.amount),
                    'status': 'SUCCESS',
                }
            )

        return Response({
            'success': True,
            'payment': PaymentSerializer(payment).data,
        })


class FailPaymentView(APIView):
    """PUT: Mark payment as FAILED (user cancels / delivery failed)."""

    def put(self, request, pk):
        try:
            payment = Payment.objects.get(pk=pk)
        except Payment.DoesNotExist:
            return Response({'success': False, 'message': 'Payment not found'},
                            status=status.HTTP_404_NOT_FOUND)

        if payment.status != 'PENDING':
            return Response({'success': False, 'message': f'Cannot fail payment in {payment.status} status'},
                            status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            payment.status = 'FAILED'
            payment.save()

            # Ghi outbox event PAYMENT_FAILED
            # Order-service sẽ nhận event này và cập nhật order status → CANCELLED
            create_outbox_event(
                aggregate_type=AggregateTypes.PAYMENT,
                aggregate_id=str(payment.id),
                event_type=EventTypes.PAYMENT_FAILED,
                payload={
                    'payment_id': payment.id,
                    'transaction_id': payment.transaction_id,
                    'order_id': payment.order_id,
                    'customer_id': payment.customer_id,
                    'reason': 'Payment cancelled by user',
                }
            )

        return Response({
            'success': True,
            'payment': PaymentSerializer(payment).data,
        })

