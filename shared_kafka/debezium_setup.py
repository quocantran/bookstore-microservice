"""
Debezium connector setup — auto-register PostgreSQL CDC connector.
Tương đương libs/common/src/outbox/debezium-connector.service.ts trong mid-project.

Dùng Debezium PostgreSQL connector thay vì MySQL connector.
PostgreSQL cần bật wal_level=logical.
"""
import json
import logging
import os
import time

import requests

logger = logging.getLogger('debezium_setup')


def get_debezium_url():
    host = os.environ.get('DEBEZIUM_HOST', 'localhost:8083')
    if not host.startswith('http'):
        host = f'http://{host}'
    return host


def build_connector_config():
    """
    Build Debezium PostgreSQL connector config.
    Sử dụng outbox EventRouter transform giống mid-project.
    """
    return {
        # PostgreSQL connector (thay vì MySQL như mid-project)
        'connector.class': 'io.debezium.connector.postgresql.PostgresConnector',
        'tasks.max': '1',

        # Database connection
        'database.hostname': os.environ.get('DEBEZIUM_DB_HOST', 'postgres'),
        'database.port': os.environ.get('DEBEZIUM_DB_PORT', '5432'),
        'database.user': os.environ.get('DEBEZIUM_DB_USER', 'postgres'),
        'database.password': os.environ.get('DEBEZIUM_DB_PASSWORD', 'bookstore2024'),

        # PostgreSQL specific
        'database.dbname': os.environ.get('DEBEZIUM_DB_NAME', 'bookstore_order'),
        'plugin.name': 'pgoutput',
        'publication.autocreate.mode': 'all_tables',
        'publication.name': 'dbz_publication',
        'slot.name': 'debezium_outbox_slot',

        # Topic prefix
        'topic.prefix': os.environ.get('DEBEZIUM_TOPIC_PREFIX', 'ecommerce'),

        # Monitor outbox tables across all databases
        'schema.include.list': 'public',
        'table.include.list': 'public.outbox',

        # Schema history
        'schema.history.internal.kafka.bootstrap.servers':
            os.environ.get('DEBEZIUM_KAFKA_BOOTSTRAP', 'kafka:9092'),
        'schema.history.internal.kafka.topic':
            '_schema_history_ecommerce',

        # Outbox EventRouter transform (giống mid-project)
        'transforms': 'outbox',
        'transforms.outbox.type': 'io.debezium.transforms.outbox.EventRouter',
        'transforms.outbox.table.expand.json.payload': 'true',
        'transforms.outbox.table.field.event.id': 'id',
        'transforms.outbox.table.field.event.key': 'aggregate_id',
        'transforms.outbox.table.field.event.type': 'event_type',
        'transforms.outbox.table.field.event.payload': 'payload',
        'transforms.outbox.table.fields.additional.placement':
            'event_type:header:eventType',
        'transforms.outbox.route.by.field': 'aggregate_type',
        'transforms.outbox.route.topic.replacement': '${routedByValue}.events',

        # Converters
        'key.converter': 'org.apache.kafka.connect.storage.StringConverter',
        'value.converter': 'org.apache.kafka.connect.json.JsonConverter',
        'value.converter.schemas.enable': 'false',
        'tombstones.on.delete': 'false',
        'include.schema.changes': 'false',
    }


def build_multi_db_connector_config(db_name, slot_suffix):
    """Build connector config for a specific database."""
    base = build_connector_config()
    base['database.dbname'] = db_name
    base['slot.name'] = f'debezium_outbox_{slot_suffix}'
    base['topic.prefix'] = f'ecommerce_{slot_suffix}'
    return base


# Connectors for each service database
CONNECTORS = {
    'outbox-order': {
        'db_name': os.environ.get('ORDER_DB_NAME', 'bookstore_order'),
        'slot_suffix': 'order',
    },
    'outbox-payment': {
        'db_name': os.environ.get('PAY_DB_NAME', 'bookstore_pay'),
        'slot_suffix': 'payment',
    },
    'outbox-shipping': {
        'db_name': os.environ.get('SHIP_DB_NAME', 'bookstore_ship'),
        'slot_suffix': 'shipping',
    },
    # product-service dùng MySQL → chỉ consume events, không produce CDC
}



def wait_for_debezium(max_retries=30, delay=2):
    """Wait until Debezium Connect is ready."""
    base_url = get_debezium_url()
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(base_url, timeout=5)
            if resp.ok:
                logger.info("Debezium Connect is ready")
                return True
        except Exception:
            pass

        if attempt == max_retries:
            logger.error("Debezium not ready after max retries")
            return False

        logger.warning(f"Debezium not ready, retry {attempt}/{max_retries}...")
        time.sleep(delay)
    return False


def register_all_connectors():
    """Register Debezium connectors for all service databases."""
    if not wait_for_debezium():
        return False

    base_url = get_debezium_url()

    try:
        existing = requests.get(f'{base_url}/connectors', timeout=5).json()
    except Exception as e:
        logger.error(f"Failed to list connectors: {e}")
        return False

    for connector_name, config_data in CONNECTORS.items():
        connector_config = build_multi_db_connector_config(
            config_data['db_name'], config_data['slot_suffix']
        )

        if connector_name in existing:
            # Update existing connector
            try:
                resp = requests.put(
                    f'{base_url}/connectors/{connector_name}/config',
                    headers={'Content-Type': 'application/json'},
                    json=connector_config,
                    timeout=10,
                )
                if resp.ok:
                    logger.info(f"Updated connector: {connector_name}")
                else:
                    logger.error(f"Failed to update {connector_name}: {resp.text}")
            except Exception as e:
                logger.error(f"Error updating {connector_name}: {e}")
        else:
            # Create new connector
            payload = {
                'name': connector_name,
                'config': connector_config,
            }
            try:
                resp = requests.post(
                    f'{base_url}/connectors',
                    headers={'Content-Type': 'application/json'},
                    json=payload,
                    timeout=10,
                )
                if resp.ok or resp.status_code == 201:
                    logger.info(f"Registered connector: {connector_name}")
                else:
                    logger.error(f"Failed to register {connector_name}: {resp.text}")
            except Exception as e:
                logger.error(f"Error registering {connector_name}: {e}")

    return True


def register_single_connector(connector_name, db_name, slot_suffix):
    """Register a single Debezium connector for a specific database."""
    if not wait_for_debezium():
        return False

    base_url = get_debezium_url()
    connector_config = build_multi_db_connector_config(db_name, slot_suffix)

    payload = {
        'name': connector_name,
        'config': connector_config,
    }

    try:
        # Try PUT first (upsert)
        resp = requests.put(
            f'{base_url}/connectors/{connector_name}/config',
            headers={'Content-Type': 'application/json'},
            json=connector_config,
            timeout=10,
        )
        if resp.ok:
            logger.info(f"Upserted connector: {connector_name}")
            return True

        # If not found, POST to create
        resp = requests.post(
            f'{base_url}/connectors',
            headers={'Content-Type': 'application/json'},
            json=payload,
            timeout=10,
        )
        if resp.ok or resp.status_code == 201:
            logger.info(f"Registered connector: {connector_name}")
            return True

        logger.error(f"Failed to register {connector_name}: {resp.text}")
        return False
    except Exception as e:
        logger.error(f"Error registering connector: {e}")
        return False
