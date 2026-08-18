"""Idempotency service to ensure exactly-once processing for Kafka events."""
import uuid
from datetime import datetime, timezone
from django.db import connection, IntegrityError


def try_claim_event(event_id, event_type):
    """Attempt to claim an event. Returns True if successful, False if duplicate."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO processed_events (id, event_id, event_type, processed_at)
                VALUES (%s, %s, %s, %s)
                """,
                [str(uuid.uuid4()), event_id, event_type,
                 datetime.now(timezone.utc).isoformat()]
            )
        return True
    except IntegrityError:
        # event_id already exists -> duplicate
        return False


def release_claim(event_id):
    """Release event claim on processing failure to allow retry."""
    with connection.cursor() as cursor:
        cursor.execute(
            "DELETE FROM processed_events WHERE event_id = %s",
            [event_id]
        )


def process_with_idempotency(event_id, event_type, handler_fn):
    """
    Wrapper: claim event → chạy handler → nếu lỗi thì release claim.

    Args:
        event_id: ID unique của event (từ Debezium header)
        event_type: Loại event (e.g. 'ORDER_CREATED')
        handler_fn: callable() sẽ được gọi nếu event chưa xử lý

    Returns:
        True nếu đã xử lý, False nếu duplicate/skipped.
    """
    claimed = try_claim_event(event_id, event_type)
    if not claimed:
        return False

    try:
        handler_fn()
        return True
    except Exception:
        release_claim(event_id)
        raise
