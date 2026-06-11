"""
Service client for inter-service communication (REST API only).
Uses a persistent requests.Session with connection pooling to avoid
creating a new TCP socket on every inter-service HTTP call.
"""
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


def _build_session() -> requests.Session:
    """Create a session with connection pooling and no retries (fail fast)."""
    session = requests.Session()
    adapter = HTTPAdapter(
        pool_connections=20,   # number of connection pools (one per host)
        pool_maxsize=20,       # max connections per pool
        max_retries=Retry(total=0),  # no retries — fail fast
    )
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    return session


# Single shared session — reuses TCP connections across requests
_session = _build_session()


class ServiceClient:
    """Client for communicating with microservices via shared connection pool."""

    TIMEOUT = 5

    @staticmethod
    def get(url, params=None, timeout=None):
        try:
            response = _session.get(
                url, params=params,
                timeout=ServiceClient.TIMEOUT if timeout is None else timeout
            )
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                return None
            else:
                logger.error(f"GET {url} returned {response.status_code}")
                return None
        except requests.RequestException as e:
            logger.error(f"GET {url} failed: {e}")
            return None

    @staticmethod
    def post(url, data=None, headers=None, timeout=None):
        try:
            response = _session.post(
                url, json=data, headers=headers,
                timeout=ServiceClient.TIMEOUT if timeout is None else timeout
            )
            if response.status_code in [200, 201]:
                return response.json()
            else:
                logger.error(f"POST {url} returned {response.status_code}: {response.text}")
                try:
                    return response.json()
                except Exception:
                    return None
        except requests.RequestException as e:
            logger.error(f"POST {url} failed: {e}")
            return None

    @staticmethod
    def put(url, data=None, headers=None, timeout=None):
        try:
            response = _session.put(
                url, json=data, headers=headers,
                timeout=ServiceClient.TIMEOUT if timeout is None else timeout
            )
            if response.status_code == 200:
                return response.json()
            else:
                try:
                    return response.json()
                except Exception:
                    return None
        except requests.RequestException as e:
            logger.error(f"PUT {url} failed: {e}")
            return None

    @staticmethod
    def delete(url, headers=None, timeout=None):
        try:
            response = _session.delete(
                url, headers=headers,
                timeout=ServiceClient.TIMEOUT if timeout is None else timeout
            )
            return response.status_code in [200, 204]
        except requests.RequestException as e:
            logger.error(f"DELETE {url} failed: {e}")
            return False


class ProductService:
    BASE_URL = getattr(settings, 'PRODUCT_SERVICE_URL', 'http://127.0.0.1:8004')

    @classmethod
    def get_products(cls, params=None):
        result = ServiceClient.get(f"{cls.BASE_URL}/api/products/", params)
        if isinstance(result, list):
            return result
        if result and 'results' in result:
            return result['results']
        return result or []

    @classmethod
    def get_product(cls, product_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/products/{product_id}/")

    @classmethod
    def create_product(cls, data):
        return ServiceClient.post(f"{cls.BASE_URL}/api/products/", data)

    @classmethod
    def update_product(cls, product_id, data):
        return ServiceClient.put(f"{cls.BASE_URL}/api/products/{product_id}/", data)

    @classmethod
    def delete_product(cls, product_id):
        return ServiceClient.delete(f"{cls.BASE_URL}/api/products/{product_id}/")

    @classmethod
    def get_categories(cls, params=None):
        result = ServiceClient.get(f"{cls.BASE_URL}/api/categories/", params)
        if result and 'categories' in result:
            return result['categories']
        if isinstance(result, list):
            return result
        return result or []

    @classmethod
    def create_category(cls, data):
        return ServiceClient.post(f"{cls.BASE_URL}/api/categories/", data)

    @classmethod
    def update_category(cls, category_id, data):
        return ServiceClient.put(f"{cls.BASE_URL}/api/categories/{category_id}/", data)

    @classmethod
    def delete_category(cls, category_id):
        return ServiceClient.delete(f"{cls.BASE_URL}/api/categories/{category_id}/")


class CustomerService:
    BASE_URL = getattr(settings, 'CUSTOMER_SERVICE_URL', 'http://customer-service:8000')

    @classmethod
    def register(cls, data):
        return ServiceClient.post(f"{cls.BASE_URL}/api/customers/", data)

    @classmethod
    def login(cls, email, password):
        return ServiceClient.post(f"{cls.BASE_URL}/api/login/", {
            'email': email, 'password': password
        })

    @classmethod
    def get_customer(cls, customer_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/customers/{customer_id}/")

    @classmethod
    def update_customer(cls, customer_id, data):
        return ServiceClient.put(f"{cls.BASE_URL}/api/customers/{customer_id}/", data)

    @classmethod
    def get_addresses(cls, customer_id):
        result = ServiceClient.get(f"{cls.BASE_URL}/api/customers/{customer_id}/addresses/")
        if result and 'addresses' in result:
            return result['addresses']
        return []

    @classmethod
    def create_address(cls, customer_id, data):
        return ServiceClient.post(f"{cls.BASE_URL}/api/customers/{customer_id}/addresses/", data)

    @classmethod
    def delete_address(cls, customer_id, address_id):
        return ServiceClient.delete(f"{cls.BASE_URL}/api/customers/{customer_id}/addresses/{address_id}/")

    @classmethod
    def set_default_address(cls, customer_id, address_id):
        return ServiceClient.post(f"{cls.BASE_URL}/api/customers/{customer_id}/addresses/{address_id}/set-default/", {})


class CartService:
    BASE_URL = getattr(settings, 'CART_SERVICE_URL', 'http://cart-service:8000')

    @classmethod
    def get_cart_summary(cls, customer_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/carts/{customer_id}/summary/")

    @classmethod
    def add_item(cls, customer_id, product_id, quantity=1):
        return ServiceClient.post(f"{cls.BASE_URL}/api/carts/{customer_id}/items/", {
            'product_id': product_id, 'quantity': quantity
        })

    @classmethod
    def update_item(cls, customer_id, item_id, quantity):
        return ServiceClient.put(f"{cls.BASE_URL}/api/carts/{customer_id}/items/{item_id}/", {
            'quantity': quantity
        })

    @classmethod
    def remove_item(cls, customer_id, item_id):
        return ServiceClient.delete(f"{cls.BASE_URL}/api/carts/{customer_id}/items/{item_id}/")


class OrderService:
    BASE_URL = getattr(settings, 'ORDER_SERVICE_URL', 'http://order-service:8000')

    @classmethod
    def create_order(cls, data):
        return ServiceClient.post(f"{cls.BASE_URL}/api/orders/", data)

    @classmethod
    def get_orders(cls, customer_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/customers/{customer_id}/orders/")

    @classmethod
    def get_order(cls, order_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/orders/{order_id}/")

    @classmethod
    def get_all_orders(cls):
        return ServiceClient.get(f"{cls.BASE_URL}/api/orders/")

    @classmethod
    def update_order_status(cls, order_id, new_status):
        return ServiceClient.put(f"{cls.BASE_URL}/api/orders/{order_id}/", {'status': new_status})


class CommentRateService:
    BASE_URL = getattr(settings, 'COMMENT_RATE_SERVICE_URL', 'http://comment-rate-service:8000')

    @classmethod
    def get_product_reviews(cls, product_id):
        """List all reviews for a product."""
        return ServiceClient.get(f"{cls.BASE_URL}/api/reviews/", params={'product_id': product_id})

    @classmethod
    def get_product_rating(cls, product_id):
        """Aggregated rating summary (average, distribution, total)."""
        return ServiceClient.get(f"{cls.BASE_URL}/api/reviews/summary/{product_id}/")

    @classmethod
    def get_my_review(cls, product_id, customer_id):
        """Fetch the customer's existing review for a product (for pre-fill). Returns None if not found."""
        return ServiceClient.get(
            f"{cls.BASE_URL}/api/reviews/my/",
            params={'product_id': product_id, 'customer_id': customer_id}
        )

    @classmethod
    def create_review(cls, data):
        """Create or update a review (upsert by product_id + customer_id)."""
        return ServiceClient.post(f"{cls.BASE_URL}/api/reviews/", data)


class ShipService:
    BASE_URL = getattr(settings, 'SHIP_SERVICE_URL', 'http://ship-service:8000')

    @classmethod
    def get_shipping_methods(cls):
        return ServiceClient.get(f"{cls.BASE_URL}/api/shipping-methods/")

    @classmethod
    def track_shipment(cls, tracking_number):
        return ServiceClient.get(f"{cls.BASE_URL}/api/shipments/tracking/{tracking_number}/")

    @classmethod
    def track_by_order_id(cls, order_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/shipments/order/{order_id}/")


class StaffService:
    BASE_URL = getattr(settings, 'STAFF_SERVICE_URL', 'http://staff-service:8000')

    @classmethod
    def login(cls, email, password):
        return ServiceClient.post(f"{cls.BASE_URL}/api/login/", {
            'email': email, 'password': password
        })

    @classmethod
    def get_staff(cls, staff_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/staff/{staff_id}/")

    @classmethod
    def update_staff(cls, staff_id, data):
        return ServiceClient.put(f"{cls.BASE_URL}/api/staff/{staff_id}/", data)


class PayService:
    BASE_URL = getattr(settings, 'PAY_SERVICE_URL', 'http://pay-service:8008')

    @classmethod
    def create_payment(cls, order_id, customer_id, amount):
        return ServiceClient.post(f"{cls.BASE_URL}/api/payments/", {
            'order_id': order_id,
            'customer_id': customer_id,
            'method': 'COD',
            'amount': str(amount),
        })

    @classmethod
    def get_payment_by_order(cls, order_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/payments/order/{order_id}/")

    @classmethod
    def confirm_payment(cls, payment_id):
        return ServiceClient.put(f"{cls.BASE_URL}/api/payments/{payment_id}/confirm/")

    @classmethod
    def fail_payment(cls, payment_id):
        return ServiceClient.put(f"{cls.BASE_URL}/api/payments/{payment_id}/fail/")


class RecommenderService:
    BASE_URL = getattr(settings, 'RECOMMENDER_SERVICE_URL', 'http://recommender-service:8011')

    @classmethod
    def get_customer_recommendations(cls, customer_id, limit=8):
        return ServiceClient.get(
            f"{cls.BASE_URL}/api/recommendations/customer/{customer_id}/",
            params={'limit': limit}
        )

    @classmethod
    def get_similar_products(cls, product_id, limit=4):
        return ServiceClient.get(
            f"{cls.BASE_URL}/api/recommendations/products/{product_id}/similar/",
            params={'limit': limit}
        )

    @classmethod
    def get_popular_books(cls, limit=8, days=30):
        return ServiceClient.get(
            f"{cls.BASE_URL}/api/recommendations/popular/",
            params={'limit': limit, 'days': days}
        )

    @classmethod
    def record_view(cls, product_id, customer_id=None):
        payload = {'product_id': product_id}
        if customer_id is not None:
            payload['customer_id'] = customer_id
        return ServiceClient.post(f"{cls.BASE_URL}/api/recommendations/record-view/", payload)

    @classmethod
    def chatbot(cls, data):
        # Chatbot can take longer on first request (model/index lazy load), so use longer timeout.
        return ServiceClient.post(f"{cls.BASE_URL}/api/ai/chatbot/", data, timeout=30)

    @classmethod
    def chat_history(cls, session_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/ai/chatbot/history/{session_id}/")

    @classmethod
    def get_user_session(cls, user_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/ai/chatbot/session/user/{user_id}/")


