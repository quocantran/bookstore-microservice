"""
Kafka consumer cho product-service.
Lắng nghe ORDER_CREATED → decrease stock, ORDER_CANCELLED → increase stock.

Product-service dùng MySQL, nên cần tạo bảng processed_events riêng (không dùng outbox
vì product-service không sản sinh event CDC — chỉ consume).
"""
import sys
import os
import logging
import django

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_service.settings')
django.setup()

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from django.db import transaction, IntegrityError, connection
from shared_kafka.kafka_consumer import BaseKafkaConsumer
from shared_kafka.event_types import EventTypes, KafkaTopics

from app.models import Product

logger = logging.getLogger('product_consumer')


def ensure_processed_events_table():
    """Tạo bảng processed_events trong MySQL nếu chưa có."""
    with connection.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS processed_events (
                id VARCHAR(36) PRIMARY KEY,
                event_id VARCHAR(50) UNIQUE NOT NULL,
                event_type VARCHAR(255) NOT NULL,
                processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def try_claim(event_id, event_type):
    """MySQL version of idempotency check."""
    import uuid
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO processed_events (id, event_id, event_type) VALUES (%s, %s, %s)",
                [str(uuid.uuid4()), event_id, event_type]
            )
        return True
    except IntegrityError:
        return False


def release_claim(event_id):
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM processed_events WHERE event_id = %s", [event_id])


class ProductKafkaConsumer(BaseKafkaConsumer):
    """
    Consumer cho product-service.
    Subscribe vào order.events.
    """

    RELEVANT_EVENTS = [
        EventTypes.ORDER_CREATED,
        EventTypes.ORDER_CANCELLED,
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ensure_processed_events_table()

    def handle_event(self, event_type, event_id, payload, headers):
        if event_type not in self.RELEVANT_EVENTS:
            return

        claimed = try_claim(event_id, event_type)
        if not claimed:
            logger.info(f"Skipped duplicate event: {event_type} id={event_id}")
            return

        try:
            if event_type == EventTypes.ORDER_CREATED:
                self._handle_order_created(payload)
            elif event_type == EventTypes.ORDER_CANCELLED:
                self._handle_order_cancelled(payload)
            logger.info(f"Processed event: {event_type} for order {payload.get('order_id')}")
        except Exception as e:
            release_claim(event_id)
            logger.error(f"Error handling {event_type}: {e}", exc_info=True)

    def _handle_order_created(self, payload):
        """ORDER_CREATED → decrease stock cho từng item."""
        items = payload.get('items', [])
        order_id = payload.get('order_id')

        for item in items:
            pid = item.get('product_id', 0)
            qty = item.get('quantity', 0)
            if not pid or not qty:
                continue

            try:
                with transaction.atomic():
                    product = Product.objects.select_for_update().get(pk=pid)
                    if product.stock >= qty:
                        product.stock -= qty
                        product.save(update_fields=['stock'])
                        logger.info(f"Decreased stock: product {pid} by {qty} (order {order_id})")
                    else:
                        logger.warning(
                            f"Insufficient stock for product {pid}: "
                            f"available={product.stock}, requested={qty}"
                        )
            except Product.DoesNotExist:
                logger.warning(f"Product {pid} not found for stock decrease")

    def _handle_order_cancelled(self, payload):
        """ORDER_CANCELLED → increase stock (compensating action)."""
        items = payload.get('items', [])
        order_id = payload.get('order_id')

        for item in items:
            pid = item.get('product_id', 0)
            qty = item.get('quantity', 0)
            if not pid or not qty:
                continue

            try:
                with transaction.atomic():
                    product = Product.objects.select_for_update().get(pk=pid)
                    product.stock += qty
                    product.save(update_fields=['stock'])
                    logger.info(f"Restored stock: product {pid} by {qty} (order {order_id} cancelled)")
            except Product.DoesNotExist:
                logger.warning(f"Product {pid} not found for stock restore")
