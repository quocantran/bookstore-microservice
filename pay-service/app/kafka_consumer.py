"""
Kafka consumer cho pay-service.
Lắng nghe ORDER_CREATED event → tạo payment PENDING.

Saga Choreography:
  ORDER_CREATED → tạo Payment PENDING + ghi outbox PAYMENT_CREATED
  Khi confirm/fail payment (qua REST API) → ghi outbox PAYMENT_PROCESSED / PAYMENT_FAILED
"""
import sys
import os
import logging
import django

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'pay_service.settings')
django.setup()

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from django.db import transaction as db_transaction
from shared_kafka.kafka_consumer import BaseKafkaConsumer
from shared_kafka.idempotency import process_with_idempotency
from shared_kafka.outbox_service import create_outbox_event
from shared_kafka.event_types import EventTypes, KafkaTopics, AggregateTypes

from app.models import Payment

logger = logging.getLogger('pay_consumer')


class PayKafkaConsumer(BaseKafkaConsumer):
    """
    Consumer cho pay-service.
    Subscribe vào order.events.
    """

    RELEVANT_EVENTS = [
        EventTypes.ORDER_CREATED,
        EventTypes.ORDER_CANCELLED,
    ]

    def handle_event(self, event_type, event_id, payload, headers):
        if event_type not in self.RELEVANT_EVENTS:
            return

        def _handler():
            if event_type == EventTypes.ORDER_CREATED:
                self._handle_order_created(payload)
            elif event_type == EventTypes.ORDER_CANCELLED:
                self._handle_order_cancelled(payload)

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
        ORDER_CREATED → tạo Payment PENDING + ghi outbox PAYMENT_CREATED.
        """
        order_id = payload.get('order_id')
        customer_id = payload.get('customer_id')
        amount = payload.get('total_amount', '0')
        payment_method = payload.get('payment_method', 'COD')

        if not order_id or not customer_id:
            logger.warning(f"Missing order_id or customer_id in ORDER_CREATED payload")
            return

        # Kiểm tra đã có payment cho order này chưa
        if Payment.objects.filter(order_id=order_id).exists():
            logger.info(f"Payment already exists for order {order_id}, skipping")
            return

        with db_transaction.atomic():
            payment = Payment.objects.create(
                order_id=order_id,
                customer_id=customer_id,
                method=payment_method,
                amount=amount,
                status='PENDING',
            )

            # Ghi outbox event PAYMENT_CREATED
            create_outbox_event(
                aggregate_type=AggregateTypes.PAYMENT,
                aggregate_id=str(payment.id),
                event_type=EventTypes.PAYMENT_CREATED,
                payload={
                    'payment_id': payment.id,
                    'transaction_id': payment.transaction_id,
                    'order_id': order_id,
                    'customer_id': customer_id,
                    'amount': str(amount),
                    'method': payment_method,
                    'status': 'PENDING',
                }
            )

        logger.info(f"Created payment {payment.transaction_id} for order {order_id}")

    def _handle_order_cancelled(self, payload):
        """
        ORDER_CANCELLED → fail payment nếu còn PENDING.
        """
        order_id = payload.get('order_id')
        if not order_id:
            return

        try:
            payment = Payment.objects.get(order_id=order_id)
            if payment.status == 'PENDING':
                with db_transaction.atomic():
                    payment.status = 'FAILED'
                    payment.save(update_fields=['status', 'updated_at'])

                    create_outbox_event(
                        aggregate_type=AggregateTypes.PAYMENT,
                        aggregate_id=str(payment.id),
                        event_type=EventTypes.PAYMENT_FAILED,
                        payload={
                            'payment_id': payment.id,
                            'order_id': order_id,
                            'reason': 'Order cancelled',
                        }
                    )
                logger.info(f"Payment {payment.transaction_id} FAILED (order cancelled)")
        except Payment.DoesNotExist:
            logger.info(f"No payment found for cancelled order {order_id}")
