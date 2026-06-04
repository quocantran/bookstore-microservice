"""
Management command: chạy Kafka consumer cho pay-service.
Usage: python manage.py run_kafka_consumer
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from django.core.management.base import BaseCommand
from shared_kafka.event_types import KafkaTopics


class Command(BaseCommand):
    help = 'Run Kafka consumer for pay-service (listens to order.events)'

    def handle(self, *args, **options):
        from app.kafka_consumer import PayKafkaConsumer

        self.stdout.write(self.style.SUCCESS('Starting Pay Kafka Consumer...'))

        consumer = PayKafkaConsumer(
            topics=[KafkaTopics.ORDER_EVENTS],
            group_id='pay-service-group',
        )

        try:
            consumer.start()
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING('Consumer stopped'))
