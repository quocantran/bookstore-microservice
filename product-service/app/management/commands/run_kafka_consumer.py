"""
Management command: chạy Kafka consumer cho product-service.
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from django.core.management.base import BaseCommand
from shared_kafka.event_types import KafkaTopics


class Command(BaseCommand):
    help = 'Run Kafka consumer for product-service (listens to order.events)'

    def handle(self, *args, **options):
        from app.kafka_consumer import ProductKafkaConsumer

        self.stdout.write(self.style.SUCCESS('Starting Product Kafka Consumer...'))

        consumer = ProductKafkaConsumer(
            topics=[KafkaTopics.ORDER_EVENTS],
            group_id='product-service-group',
        )

        try:
            consumer.start()
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING('Consumer stopped'))
