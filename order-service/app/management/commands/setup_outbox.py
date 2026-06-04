"""
Management command: tạo bảng outbox + processed_events cho order-service.
Usage: python manage.py setup_outbox
"""
import sys
import os

# Thêm project root vào sys.path để import shared_kafka
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from django.core.management.base import BaseCommand
from shared_kafka.migrations_sql import create_outbox_tables


class Command(BaseCommand):
    help = 'Create outbox and processed_events tables for CDC'

    def handle(self, *args, **options):
        self.stdout.write('Creating outbox tables...')
        try:
            create_outbox_tables()
            self.stdout.write(self.style.SUCCESS('[OK] Outbox tables created successfully'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'[ERR] Error: {e}'))
