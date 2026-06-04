"""
Idempotency service — đảm bảo mỗi Kafka event chỉ xử lý 1 lần.
Tương đương libs/common/src/outbox/idempotency.service.ts trong mid-project.
"""
import uuid
from datetime import datetime, timezone
from django.db import connection, IntegrityError


def try_claim_event(event_id, event_type):
    """
    Thử claim 1 event để xử lý. Return True nếu claim thành công.
    Return False nếu event đã được xử lý trước đó (duplicate).
    """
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
        # event_id đã tồn tại → duplicate
        return False


def release_claim(event_id):
    """
    Xóa claim nếu xử lý thất bại — cho phép retry.
    """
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
