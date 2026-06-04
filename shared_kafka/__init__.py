"""
shared_kafka — Thư viện dùng chung cho CDC + Kafka + Outbox Pattern.

Cung cấp:
  - event_types: Định nghĩa aggregate types, event types, Kafka topics
  - outbox_model: Django model OutboxEvent
  - processed_event_model: Django model ProcessedEvent (idempotency)
  - outbox_service: Helper ghi event vào outbox table
  - kafka_consumer: Base consumer class
  - idempotency: Idempotency check
  - debezium_setup: Auto-register Debezium connector
"""
