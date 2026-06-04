"""
Kafka consumer cho order-service.
Lắng nghe events từ payment và shipping services để cập nhật order status.

Saga Choreography:
  - PAYMENT_PROCESSED → cập nhật order status PAID
  - PAYMENT_FAILED → cập nhật order status CANCELLED
  - SHIPMENT_CREATED → cập nhật tracking_number
  - STOCK_DECREASE_FAILED → cập nhật order status CANCELLED (compensate)
"""
import sys
import os
import logging
import django

# Setup Django trước khi import models
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'order_service.settings')
django.setup()

# Thêm shared_kafka vào path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from shared_kafka.kafka_consumer import BaseKafkaConsumer
from shared_kafka.idempotency import process_with_idempotency
from shared_kafka.event_types import EventTypes, KafkaTopics

from app.models import Order

logger = logging.getLogger('order_consumer')


class OrderKafkaConsumer(BaseKafkaConsumer):
    """
    Consumer cho order-service.
    Subscribe vào payment.events và shipping.events.
    """

    RELEVANT_EVENTS = [
        EventTypes.PAYMENT_PROCESSED,
        EventTypes.PAYMENT_FAILED,
        EventTypes.SHIPMENT_CREATED,
        EventTypes.STOCK_DECREASE_FAILED,
    ]

    def handle_event(self, event_type, event_id, payload, headers):
        if event_type not in self.RELEVANT_EVENTS:
            return

        def _handler():
            if event_type == EventTypes.PAYMENT_PROCESSED:
                self._handle_payment_processed(payload)
            elif event_type == EventTypes.PAYMENT_FAILED:
                self._handle_payment_failed(payload)
            elif event_type == EventTypes.SHIPMENT_CREATED:
                self._handle_shipment_created(payload)
            elif event_type == EventTypes.STOCK_DECREASE_FAILED:
                self._handle_stock_decrease_failed(payload)

        try:
            processed = process_with_idempotency(event_id, event_type, _handler)
            if processed:
                logger.info(f"Processed event: {event_type} for order {payload.get('order_id')}")
            else:
                logger.info(f"Skipped duplicate event: {event_type} id={event_id}")
        except Exception as e:
            logger.error(f"Error handling {event_type}: {e}", exc_info=True)

    def _handle_payment_processed(self, payload):
        """Payment confirmed → order status = PAID"""
        order_id = payload.get('order_id')
        if not order_id:
            return
        try:
            order = Order.objects.get(pk=order_id)
            if order.status in ['PENDING', 'APPROVED', 'DELIVERED']:
                order.status = 'PAID'
                order.save(update_fields=['status', 'updated_at'])
                logger.info(f"Order {order.order_number} → PAID")
        except Order.DoesNotExist:
            logger.warning(f"Order {order_id} not found")

    def _handle_payment_failed(self, payload):
        """Payment failed → order status = CANCELLED"""
        order_id = payload.get('order_id')
        if not order_id:
            return
        try:
            order = Order.objects.get(pk=order_id)
            if order.status not in ['PAID', 'CANCELLED']:
                order.status = 'CANCELLED'
                order.save(update_fields=['status', 'updated_at'])
                logger.info(f"Order {order.order_number} → CANCELLED (payment failed)")
        except Order.DoesNotExist:
            logger.warning(f"Order {order_id} not found")

    def _handle_shipment_created(self, payload):
        """Shipment created → update tracking number"""
        order_id = payload.get('order_id')
        tracking_number = payload.get('tracking_number', '')
        if not order_id or not tracking_number:
            return
        try:
            order = Order.objects.get(pk=order_id)
            if not order.tracking_number:
                order.tracking_number = tracking_number
                order.save(update_fields=['tracking_number', 'updated_at'])
                logger.info(f"Order {order.order_number} tracking: {tracking_number}")
        except Order.DoesNotExist:
            logger.warning(f"Order {order_id} not found")

    def _handle_stock_decrease_failed(self, payload):
        """Stock decrease failed → cancel order (compensating action)"""
        order_id = payload.get('order_id')
        if not order_id:
            return
        try:
            order = Order.objects.get(pk=order_id)
            if order.status not in ['PAID', 'CANCELLED']:
                order.status = 'CANCELLED'
                order.save(update_fields=['status', 'updated_at'])
                logger.info(f"Order {order.order_number} → CANCELLED (stock failed)")
        except Order.DoesNotExist:
            logger.warning(f"Order {order_id} not found")
