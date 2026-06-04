"""
SQL migration script để tạo bảng outbox và processed_events.
Dùng cho các service Django — chạy qua management command hoặc raw SQL.
"""

OUTBOX_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS outbox (
    id VARCHAR(36) PRIMARY KEY,
    aggregate_type VARCHAR(255) NOT NULL,
    aggregate_id VARCHAR(50) NOT NULL,
    event_type VARCHAR(255) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    processed BOOLEAN DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_outbox_aggregate ON outbox (aggregate_type, aggregate_id);
CREATE INDEX IF NOT EXISTS idx_outbox_event_type ON outbox (event_type);
CREATE INDEX IF NOT EXISTS idx_outbox_processed ON outbox (processed);
"""

PROCESSED_EVENTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS processed_events (
    id VARCHAR(36) PRIMARY KEY,
    event_id VARCHAR(50) UNIQUE NOT NULL,
    event_type VARCHAR(255) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_processed_events_event_id ON processed_events (event_id);
"""

# Publication cho Debezium CDC (PostgreSQL specific)
PUBLICATION_SQL = """
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'dbz_publication') THEN
        CREATE PUBLICATION dbz_publication FOR TABLE outbox;
    END IF;
END $$;
"""


def create_outbox_tables(using='default'):
    """Tạo bảng outbox + processed_events bằng raw SQL."""
    from django.db import connections

    conn = connections[using]
    with conn.cursor() as cursor:
        cursor.execute(OUTBOX_TABLE_SQL)
        cursor.execute(PROCESSED_EVENTS_TABLE_SQL)
        # Publication is optional — may fail if wal_level != logical
        try:
            cursor.execute(PUBLICATION_SQL)
        except Exception:
            pass  # Publication will be created when Debezium connects
