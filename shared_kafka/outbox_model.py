"""OutboxEvent model for Transactional Outbox Pattern with Debezium CDC."""
import uuid
from django.db import models


class OutboxEvent(models.Model):
    """Outbox table for CDC event routing across microservices."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    aggregate_type = models.CharField(max_length=255, db_index=True)
    aggregate_id = models.CharField(max_length=50, db_index=True)
    event_type = models.CharField(max_length=255, db_index=True)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False, db_index=True)

    class Meta:
        db_table = 'outbox'
        # Allow each service to manage its own outbox table
        app_label = 'shared_kafka'
        indexes = [
            models.Index(fields=['aggregate_type', 'aggregate_id']),
        ]

    def __str__(self):
        return f"[{self.event_type}] {self.aggregate_type}:{self.aggregate_id}"
