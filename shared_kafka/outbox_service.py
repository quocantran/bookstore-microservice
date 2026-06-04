"""
Outbox service — helper để ghi event vào outbox table trong cùng transaction.
Tương đương libs/common/src/outbox/outbox.service.ts trong mid-project.
"""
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

    # Thêm metadata vào payload
    enriched_payload = {
        **payload,
        'timestamp': now,
    }

    # Dùng raw SQL để tránh phụ thuộc vào Django model registry
    # (vì shared_kafka không phải Django app chính thức)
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
