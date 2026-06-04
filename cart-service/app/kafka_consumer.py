"""
Kafka consumer cho cart-service.
Lắng nghe ORDER_CREATED → clear cart cho customer.
"""
import sys
import os
import logging
import django

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cart_service.settings')
django.setup()

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from shared_kafka.kafka_consumer import BaseKafkaConsumer
from shared_kafka.idempotency import process_with_idempotency
from shared_kafka.event_types import EventTypes, KafkaTopics

from app.models import Cart

logger = logging.getLogger('cart_consumer')


class CartKafkaConsumer(BaseKafkaConsumer):
    """
    Consumer cho cart-service.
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
                logger.info(f"Processed event: {event_type} for customer {payload.get('customer_id')}")
            else:
                logger.info(f"Skipped duplicate event: {event_type} id={event_id}")
        except Exception as e:
            logger.error(f"Error handling {event_type}: {e}", exc_info=True)

    def _handle_order_created(self, payload):
        """ORDER_CREATED → clear cart cho customer."""
        customer_id = payload.get('customer_id')
        if not customer_id:
            return

        try:
            cart = Cart.objects.get(customer_id=customer_id)
            items_count = cart.items.count()
            cart.items.all().delete()
            logger.info(f"Cleared {items_count} items from cart for customer {customer_id}")
        except Cart.DoesNotExist:
            logger.info(f"No cart found for customer {customer_id}")
