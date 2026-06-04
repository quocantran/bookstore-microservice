"""
order-service views.

Flow (CDC + Outbox Pattern):
  Create order → write Order + OrderItems + OutboxEvent(ORDER_CREATED) in single TX
  Debezium CDC captures outbox INSERT → publishes to Kafka 'order.events'
  Downstream services (pay, ship, product, cart) consume and react asynchronously.

Status transitions (staff): PENDING → APPROVED → SHIPPING → DELIVERED
After DELIVERED, user confirms/cancels payment via gateway → pay-service.
"""
import sys
import os
import requests
from decimal import Decimal
from django.conf import settings
from django.db import transaction
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response

from .models import Order, OrderItem
from .serializers import OrderSerializer, CreateOrderSerializer, UpdateOrderStatusSerializer

# Thêm shared_kafka vào path (project root)
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
from shared_kafka.outbox_service import create_outbox_event
from shared_kafka.event_types import AggregateTypes, EventTypes

# Valid transitions for staff
STAFF_TRANSITIONS = {
    'PENDING': ['APPROVED', 'CANCELLED'],
    'APPROVED': ['SHIPPING', 'CANCELLED'],
    'SHIPPING': ['DELIVERED'],
    'DELIVERED': ['PAID', 'CANCELLED'],
    'PAID': [],
    'CANCELLED': [],
}


class OrderListCreate(APIView):
    """API view for listing and creating orders."""

    def get(self, request):
        orders = Order.objects.all()
        customer_id = request.query_params.get('customer_id')
        if customer_id:
            orders = orders.filter(customer_id=customer_id)
        serializer = OrderSerializer(orders, many=True)
        return Response({'success': True, 'orders': serializer.data})

    def post(self, request):
        """
        Tạo đơn hàng — Outbox Pattern (Saga Choreography).

        1. Lấy cart summary (vẫn HTTP đồng bộ vì cần data ngay)
        2. Lấy shipping cost (vẫn HTTP đồng bộ)
        3. Trong 1 transaction atomic:
           - Tạo Order + OrderItems
           - Ghi OutboxEvent ORDER_CREATED
        4. Return 201 ngay lập tức

        Debezium sẽ capture INSERT vào outbox → publish lên Kafka.
        Các service khác (pay, ship, product, cart) sẽ tự xử lý.
        """
        serializer = CreateOrderSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        customer_id = data['customer_id']

        # ── Step 1: Lấy cart summary (đồng bộ — cần data ngay) ──
        try:
            cart_response = requests.get(
                f"{settings.CART_SERVICE_URL}/api/carts/{customer_id}/summary/",
                timeout=30
            )
            if cart_response.status_code != 200:
                return Response({
                    'success': False,
                    'message': 'Cart not found or empty'
                }, status=status.HTTP_400_BAD_REQUEST)

            cart_data = cart_response.json()
            if not cart_data.get('items'):
                return Response({
                    'success': False,
                    'message': 'Cart is empty'
                }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({
                'success': False,
                'message': f'Failed to get cart: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # ── Step 2: Lấy shipping cost (đồng bộ) ──
        shipping_cost = Decimal('0')
        try:
            ship_methods_resp = requests.get(
                f"{settings.SHIP_SERVICE_URL}/api/shipping-methods/",
                timeout=5
            )
            if ship_methods_resp.status_code == 200:
                for m in ship_methods_resp.json():
                    if m.get('name', '').upper() == data['shipping_method']:
                        shipping_cost = Decimal(str(m['base_cost']))
                        break
        except Exception as e:
            print(f"Failed to fetch shipping methods: {e}")

        total_amount = Decimal(str(cart_data['total_amount'])) + shipping_cost

        # ── Step 3: Atomic transaction — Order + Outbox ──
        try:
            with transaction.atomic():
                order = Order.objects.create(
                    customer_id=customer_id,
                    total_amount=total_amount,
                    shipping_cost=shipping_cost,
                    shipping_address=data['shipping_address'],
                    recipient_name=data.get('recipient_name', ''),
                    recipient_phone=data.get('recipient_phone', ''),
                    shipping_method=data['shipping_method'],
                    payment_method='COD',
                    notes=data.get('notes', ''),
                    status='PENDING'
                )

                # Tạo order items
                items_payload = []
                for item in cart_data['items']:
                    order_item = OrderItem.objects.create(
                        order=order,
                        product_id=item.get('product_id', 0),
                        product_name=item.get('product_name') or item.get('book_title', 'Unknown'),
                        product_price=Decimal(str(item.get('product_price') or item.get('book_price', 0))),
                        product_image=item.get('product_image', ''),
                        quantity=item['quantity']
                    )
                    items_payload.append({
                        'product_id': order_item.product_id,
                        'product_name': order_item.product_name,
                        'product_price': str(order_item.product_price),
                        'product_image': order_item.product_image,
                        'quantity': order_item.quantity,
                        'subtotal': str(order_item.subtotal),
                    })

                # ── GHI OUTBOX EVENT (cùng transaction) ──
                # Debezium CDC sẽ capture INSERT này và publish lên Kafka topic 'order.events'
                create_outbox_event(
                    aggregate_type=AggregateTypes.ORDER,
                    aggregate_id=str(order.id),
                    event_type=EventTypes.ORDER_CREATED,
                    payload={
                        'order_id': order.id,
                        'order_number': order.order_number,
                        'customer_id': customer_id,
                        'total_amount': str(total_amount),
                        'shipping_cost': str(shipping_cost),
                        'shipping_address': data['shipping_address'],
                        'recipient_name': data.get('recipient_name', ''),
                        'recipient_phone': data.get('recipient_phone', ''),
                        'shipping_method': data['shipping_method'],
                        'payment_method': 'COD',
                        'items': items_payload,
                    }
                )

                return Response({
                    'success': True,
                    'message': 'Order created successfully',
                    'order': OrderSerializer(order).data
                }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                'success': False,
                'message': f'Failed to create order: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class OrderDetail(APIView):
    """API view for order detail operations."""

    def get(self, request, pk):
        try:
            order = Order.objects.get(pk=pk)
            return Response({'success': True, 'order': OrderSerializer(order).data})
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

    def put(self, request, pk):
        """Update order status — follows STAFF_TRANSITIONS."""
        try:
            order = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = UpdateOrderStatusSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        new_status = serializer.validated_data['status']
        allowed = STAFF_TRANSITIONS.get(order.status, [])
        if new_status not in allowed:
            return Response({
                'success': False,
                'message': f'Cannot change from {order.status} to {new_status}. Allowed: {allowed}'
            }, status=status.HTTP_400_BAD_REQUEST)

        order.status = new_status
        order.save()
        return Response({'success': True, 'order': OrderSerializer(order).data})

    def delete(self, request, pk):
        try:
            order = Order.objects.get(pk=pk)
            if order.status in ['SHIPPING', 'DELIVERED', 'PAID']:
                return Response({
                    'success': False,
                    'message': 'Cannot cancel order in this status'
                }, status=status.HTTP_400_BAD_REQUEST)

            with transaction.atomic():
                order.status = 'CANCELLED'
                order.save()

                # Ghi outbox event ORDER_CANCELLED
                # Product-service sẽ nhận event này qua Kafka và restore stock
                items_data = [
                    {'product_id': item.product_id, 'quantity': item.quantity}
                    for item in order.items.all()
                ]
                create_outbox_event(
                    aggregate_type=AggregateTypes.ORDER,
                    aggregate_id=str(order.id),
                    event_type=EventTypes.ORDER_CANCELLED,
                    payload={
                        'order_id': order.id,
                        'order_number': order.order_number,
                        'customer_id': order.customer_id,
                        'items': items_data,
                        'reason': 'Cancelled by user',
                    }
                )

            return Response({'success': True, 'message': 'Order cancelled'})
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)


class OrderByNumber(APIView):
    """API view to get order by order number."""

    def get(self, request, order_number):
        try:
            order = Order.objects.get(order_number=order_number)
            return Response({'success': True, 'order': OrderSerializer(order).data})
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)


class CustomerOrders(APIView):
    """API view to get orders for a customer."""

    def get(self, request, customer_id):
        orders = Order.objects.filter(customer_id=customer_id)
        serializer = OrderSerializer(orders, many=True)
        return Response({'success': True, 'orders': serializer.data})
