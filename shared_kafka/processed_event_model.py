"""
ProcessedEvent model — idempotency tracking.
Đảm bảo mỗi Kafka event chỉ được xử lý đúng 1 lần.
Tương đương libs/common/src/entities/processed-event.entity.ts trong mid-project.
"""
import uuid
from django.db import models


class ProcessedEvent(models.Model):
    """
    Tracks which events have been processed to prevent duplicate handling.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_id = models.CharField(max_length=50, unique=True, db_index=True)
    event_type = models.CharField(max_length=255)
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'processed_events'
        app_label = 'shared_kafka'

    def __str__(self):
        return f"Processed: {self.event_id} ({self.event_type})"
