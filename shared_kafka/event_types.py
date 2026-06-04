"""
Event types, aggregate types, and Kafka topic definitions.
Tương đương libs/common/src/events/event-types.ts trong mid-project.
"""


# ── Aggregate Types ──────────────────────────────────────────────────────────
class AggregateTypes:
    ORDER = 'order'
    PAYMENT = 'payment'
    SHIPPING = 'shipping'
    PRODUCT = 'product'
    CART = 'cart'


# ── Event Types ──────────────────────────────────────────────────────────────
class EventTypes:
    # Order events (produced by order-service)
    ORDER_CREATED = 'ORDER_CREATED'
    ORDER_CANCELLED = 'ORDER_CANCELLED'
    ORDER_STATUS_UPDATED = 'ORDER_STATUS_UPDATED'

    # Payment events (produced by pay-service)
    PAYMENT_CREATED = 'PAYMENT_CREATED'
    PAYMENT_PROCESSED = 'PAYMENT_PROCESSED'
    PAYMENT_FAILED = 'PAYMENT_FAILED'

    # Shipping events (produced by ship-service)
    SHIPMENT_CREATED = 'SHIPMENT_CREATED'
    SHIPMENT_STATUS_UPDATED = 'SHIPMENT_STATUS_UPDATED'

    # Stock events (produced by product-service)
    STOCK_DECREASED = 'STOCK_DECREASED'
    STOCK_DECREASE_FAILED = 'STOCK_DECREASE_FAILED'
    STOCK_COMPENSATED = 'STOCK_COMPENSATED'

    # Cart events (produced by cart-service)
    CART_CLEARED = 'CART_CLEARED'


# ── Kafka Topics ─────────────────────────────────────────────────────────────
# Debezium EventRouter sẽ route theo aggregate_type → topic "{aggregate_type}.events"
class KafkaTopics:
    ORDER_EVENTS = 'order.events'
    PAYMENT_EVENTS = 'payment.events'
    SHIPPING_EVENTS = 'shipping.events'
    PRODUCT_EVENTS = 'product.events'
    CART_EVENTS = 'cart.events'

    @classmethod
    def all_topics(cls):
        return [
            cls.ORDER_EVENTS,
            cls.PAYMENT_EVENTS,
            cls.SHIPPING_EVENTS,
            cls.PRODUCT_EVENTS,
            cls.CART_EVENTS,
        ]
