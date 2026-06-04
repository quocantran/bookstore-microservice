"""
Base Kafka consumer — dùng kafka-python để consume messages từ Kafka topics.
Mỗi service sẽ kế thừa class này và override handle_event().
"""
import json
import logging
import signal
import sys
import os
import time

logger = logging.getLogger('kafka_consumer')


class BaseKafkaConsumer:
    """
    Base consumer class cho các Django service.
    Subscribe vào 1 hoặc nhiều Kafka topics và xử lý messages.

    Cách dùng:
        class OrderEventConsumer(BaseKafkaConsumer):
            def handle_event(self, event_type, event_id, payload, headers):
                if event_type == EventTypes.PAYMENT_PROCESSED:
                    ...

        consumer = OrderEventConsumer(
            topics=['payment.events', 'shipping.events'],
            group_id='order-service-group',
        )
        consumer.start()
    """

    def __init__(self, topics, group_id, bootstrap_servers=None):
        self.topics = topics if isinstance(topics, list) else [topics]
        self.group_id = group_id
        self.bootstrap_servers = bootstrap_servers or os.environ.get(
            'KAFKA_BOOTSTRAP_SERVERS', 'localhost:9094'
        )
        self.running = False
        self._consumer = None

    def handle_event(self, event_type, event_id, payload, headers):
        """
        Override trong subclass để xử lý event.

        Args:
            event_type: str — loại event (e.g. 'ORDER_CREATED')
            event_id: str — UUID unique của event
            payload: dict — nội dung event
            headers: dict — Kafka headers
        """
        raise NotImplementedError("Subclass must implement handle_event()")

    def start(self):
        """Start consuming messages. Blocks until stopped."""
        from kafka import KafkaConsumer
        from kafka.errors import NoBrokersAvailable

        logger.info(
            f"Starting consumer group={self.group_id} "
            f"topics={self.topics} brokers={self.bootstrap_servers}"
        )

        # Retry connecting to Kafka
        max_retries = 30
        for attempt in range(1, max_retries + 1):
            try:
                self._consumer = KafkaConsumer(
                    *self.topics,
                    bootstrap_servers=self.bootstrap_servers,
                    group_id=self.group_id,
                    auto_offset_reset='earliest',
                    enable_auto_commit=True,
                    value_deserializer=lambda m: json.loads(m.decode('utf-8')) if m else {},
                    key_deserializer=lambda k: k.decode('utf-8') if k else None,
                    consumer_timeout_ms=-1,  # block forever
                )
                logger.info("Connected to Kafka successfully")
                break
            except NoBrokersAvailable:
                if attempt == max_retries:
                    logger.error("Failed to connect to Kafka after max retries")
                    raise
                logger.warning(f"Kafka not ready, retry {attempt}/{max_retries}...")
                time.sleep(2)

        self.running = True

        # Graceful shutdown
        def _signal_handler(signum, frame):
            logger.info("Received shutdown signal, stopping consumer...")
            self.running = False

        signal.signal(signal.SIGINT, _signal_handler)
        signal.signal(signal.SIGTERM, _signal_handler)

        try:
            for message in self._consumer:
                if not self.running:
                    break
                self._process_message(message)
        except Exception as e:
            logger.error(f"Consumer error: {e}")
        finally:
            if self._consumer:
                self._consumer.close()
                logger.info("Consumer closed")

    def _process_message(self, message):
        """Parse Debezium outbox event and dispatch to handle_event()."""
        try:
            # Parse headers (Debezium gửi eventType, id trong headers)
            headers = {}
            if message.headers:
                for key, value in message.headers:
                    headers[key] = value.decode('utf-8') if isinstance(value, bytes) else str(value)

            # Event data có thể ở message.value trực tiếp
            # hoặc trong message.value['payload'] (tùy Debezium config)
            raw_value = message.value or {}

            event_type = headers.get('eventType') or raw_value.get('event_type', '')
            event_id = headers.get('id') or raw_value.get('id', '')
            payload = raw_value.get('payload', raw_value)

            if not event_type or not event_id:
                return

            logger.info(
                f"Received event: type={event_type} id={event_id} "
                f"topic={message.topic} partition={message.partition}"
            )

            self.handle_event(event_type, event_id, payload, headers)

        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)

    def stop(self):
        """Stop the consumer loop."""
        self.running = False
