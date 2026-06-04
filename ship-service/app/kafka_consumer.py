"""
Kafka consumer cho ship-service.
Lắng nghe ORDER_CREATED → tạo shipment tự động.

Saga Choreography:
  ORDER_CREATED → tạo Shipment PENDING + ghi outbox SHIPMENT_CREATED
"""
import sys
import os
import logging
import django

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ship_service.settings')
django.setup()

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from django.db import transaction as db_transaction
from django.utils import timezone
from datetime import timedelta
from shared_kafka.kafka_consumer import BaseKafkaConsumer
from shared_kafka.idempotency import process_with_idempotency
from shared_kafka.outbox_service import create_outbox_event
from shared_kafka.event_types import EventTypes, KafkaTopics, AggregateTypes

from app.models import Shipment, ShippingMethod

logger = logging.getLogger('ship_consumer')


class ShipKafkaConsumer(BaseKafkaConsumer):
    """
    Consumer cho ship-service.
    Subscribe vào order.events.
    """

    RELEVANT_EVENTS = [
        EventTypes.ORDER_CREATED,
    ]

    def handle_event(self, event_type, event_id, payload, headers):
        if event_type not in self.RELEVANT_EVENTS:
            return

        def _handler():
            if event_type == EventTypes.ORDER_CREATED:
                self._handle_order_created(payload)

        try:
            processed = process_with_idempotency(event_id, event_type, _handler)
            if processed:
                logger.info(f"Processed event: {event_type} for order {payload.get('order_id')}")
            else:
                logger.info(f"Skipped duplicate event: {event_type} id={event_id}")
        except Exception as e:
            logger.error(f"Error handling {event_type}: {e}", exc_info=True)

    def _handle_order_created(self, payload):
        """
        ORDER_CREATED → tạo Shipment PENDING + ghi outbox SHIPMENT_CREATED.
        """
        order_id = payload.get('order_id')
        customer_id = payload.get('customer_id')
        shipping_address = payload.get('shipping_address', '')
        shipping_method_code = payload.get('shipping_method', 'STANDARD')
        recipient_name = payload.get('recipient_name', '')
        recipient_phone = payload.get('recipient_phone', '')

        if not order_id:
            return

        # Kiểm tra đã có shipment cho order này chưa
        if Shipment.objects.filter(order_id=order_id).exists():
            logger.info(f"Shipment already exists for order {order_id}, skipping")
            return

        # Tìm shipping method
        shipping_method = None
        try:
            shipping_method = ShippingMethod.objects.filter(
                name__iexact=shipping_method_code, is_active=True
            ).first()
        except Exception:
            pass

        with db_transaction.atomic():
            shipment = Shipment(
                order_id=order_id,
                customer_id=customer_id,
                shipping_method=shipping_method,
                shipping_address=shipping_address,
                recipient_name=recipient_name,
                recipient_phone=recipient_phone,
                status='PENDING',
                shipping_cost=shipping_method.base_cost if shipping_method else 0,
            )
            if shipping_method:
                shipment.estimated_delivery = timezone.now() + timedelta(
                    days=shipping_method.estimated_days
                )
            shipment.save()

            # Ghi outbox event SHIPMENT_CREATED
            create_outbox_event(
                aggregate_type=AggregateTypes.SHIPPING,
                aggregate_id=str(shipment.id),
                event_type=EventTypes.SHIPMENT_CREATED,
                payload={
                    'shipment_id': shipment.id,
                    'tracking_number': shipment.tracking_number,
                    'order_id': order_id,
                    'customer_id': customer_id,
                    'status': 'PENDING',
                    'shipping_cost': str(shipment.shipping_cost),
                }
            )

        logger.info(f"Created shipment {shipment.tracking_number} for order {order_id}")
