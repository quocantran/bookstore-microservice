"""
OutboxEvent model — ghi event cùng transaction với business data.
Debezium CDC sẽ capture INSERT vào bảng này và publish lên Kafka.
Tương đương libs/common/src/entities/outbox.entity.ts trong mid-project.
"""
import uuid
from django.db import models


class OutboxEvent(models.Model):
    """
    Outbox table for CDC.
    Mỗi service cần include model này vào INSTALLED_APPS
    và chạy migration để tạo bảng 'outbox' trong DB riêng của service đó.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    aggregate_type = models.CharField(max_length=255, db_index=True)
    aggregate_id = models.CharField(max_length=50, db_index=True)
    event_type = models.CharField(max_length=255, db_index=True)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False, db_index=True)

    class Meta:
        db_table = 'outbox'
        # Cho phép mỗi service tạo bảng outbox riêng trong DB riêng
        app_label = 'shared_kafka'
        indexes = [
            models.Index(fields=['aggregate_type', 'aggregate_id']),
        ]

    def __str__(self):
        return f"[{self.event_type}] {self.aggregate_type}:{self.aggregate_id}"
