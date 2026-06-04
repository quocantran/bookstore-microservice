"""
Management command: chạy Kafka consumer cho order-service.
Usage: python manage.py run_kafka_consumer
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from django.core.management.base import BaseCommand
from shared_kafka.event_types import KafkaTopics


class Command(BaseCommand):
    help = 'Run Kafka consumer for order-service (listens to payment.events, shipping.events, product.events)'

    def handle(self, *args, **options):
        from app.kafka_consumer import OrderKafkaConsumer

        self.stdout.write(self.style.SUCCESS('Starting Order Kafka Consumer...'))

        consumer = OrderKafkaConsumer(
            topics=[
                KafkaTopics.PAYMENT_EVENTS,
                KafkaTopics.SHIPPING_EVENTS,
                KafkaTopics.PRODUCT_EVENTS,
            ],
            group_id='order-service-group',
        )

        try:
            consumer.start()
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING('Consumer stopped'))
