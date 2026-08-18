"""Outbox service helper for recording events within a database transaction."""
import uuid
import json
from datetime import datetime, timezone
from django.db import connection


def create_outbox_event(aggregate_type, aggregate_id, event_type, payload, using='default'):
    """
    Ghi 1 record vào bảng outbox.
    GỌI HÀM NÀY BÊN TRONG transaction.atomic() để đảm bảo atomicity.

    Args:
        aggregate_type: e.g. 'order', 'payment', 'shipping'
        aggregate_id: ID của entity chính (order_id, payment_id, ...)
        event_type: e.g. 'ORDER_CREATED', 'PAYMENT_PROCESSED'
        payload: dict chứa data của event
        using: database alias (default='default')
    """
    event_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    # Add metadata to payload
    enriched_payload = {
        **payload,
        'timestamp': now,
    }

    # Use raw SQL to avoid dependency on Django model registry
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO outbox (id, aggregate_type, aggregate_id, event_type, payload, created_at, processed)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            [event_id, aggregate_type, str(aggregate_id), event_type,
             json.dumps(enriched_payload), now, False]
        )

    return event_id
