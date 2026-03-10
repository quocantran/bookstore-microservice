"""
Service client for inter-service communication
"""
import requests
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class ServiceClient:
    """Client for communicating with microservices"""
    
    TIMEOUT = 30
    
    @staticmethod
    def get(url, params=None):
        try:
            response = requests.get(url, params=params, timeout=ServiceClient.TIMEOUT)
            return response.json() if response.status_code == 200 else None
        except requests.RequestException as e:
            logger.error(f"GET {url} failed: {e}")
            return None
    
    @staticmethod
    def post(url, data=None):
        try:
            response = requests.post(url, json=data, timeout=ServiceClient.TIMEOUT)
            if response.status_code in [200, 201]:
                return response.json()
            else:
                logger.error(f"POST {url} returned {response.status_code}: {response.text}")
                return None
        except requests.RequestException as e:
            logger.error(f"POST {url} failed: {e}")
            return None
    
    @staticmethod
    def put(url, data=None):
        try:
            response = requests.put(url, json=data, timeout=ServiceClient.TIMEOUT)
            return response.json() if response.status_code == 200 else None
        except requests.RequestException as e:
            logger.error(f"PUT {url} failed: {e}")
            return None
    
    @staticmethod
    def delete(url):
        try:
            response = requests.delete(url, timeout=ServiceClient.TIMEOUT)
            return response.status_code in [200, 204]
        except requests.RequestException as e:
            logger.error(f"DELETE {url} failed: {e}")
            return False


class BookService:
    BASE_URL = getattr(settings, 'BOOK_SERVICE_URL', 'http://book-service:8000')
    
    @classmethod
    def get_books(cls, search=None, category=None):
        params = {}
        if search:
            params['search'] = search
        if category:
            params['category'] = category
        result = ServiceClient.get(f"{cls.BASE_URL}/api/books/", params)
        if isinstance(result, list):
            return result
        if result and 'results' in result:
            return result['results']
        return result or []
    
    @classmethod
    def get_book(cls, book_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/books/{book_id}/")


class CustomerService:
    BASE_URL = getattr(settings, 'CUSTOMER_SERVICE_URL', 'http://customer-service:8000')
    
    @classmethod
    def register(cls, data):
        return ServiceClient.post(f"{cls.BASE_URL}/api/customers/", data)
    
    @classmethod
    def login(cls, email, password):
        return ServiceClient.post(f"{cls.BASE_URL}/api/login/", {
            'email': email,
            'password': password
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
    def update_address(cls, customer_id, address_id, data):
        return ServiceClient.put(f"{cls.BASE_URL}/api/customers/{customer_id}/addresses/{address_id}/", data)

    @classmethod
    def delete_address(cls, customer_id, address_id):
        return ServiceClient.delete(f"{cls.BASE_URL}/api/customers/{customer_id}/addresses/{address_id}/")

    @classmethod
    def set_default_address(cls, customer_id, address_id):
        return ServiceClient.post(f"{cls.BASE_URL}/api/customers/{customer_id}/addresses/{address_id}/set-default/", {})


class CartService:
    BASE_URL = getattr(settings, 'CART_SERVICE_URL', 'http://cart-service:8000')
    
    @classmethod
    def get_cart(cls, customer_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/carts/{customer_id}/")
    
    @classmethod
    def get_cart_summary(cls, customer_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/carts/{customer_id}/summary/")
    
    @classmethod
    def add_item(cls, customer_id, book_id, quantity=1):
        return ServiceClient.post(f"{cls.BASE_URL}/api/carts/{customer_id}/items/", {
            'book_id': book_id,
            'quantity': quantity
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
    def get_order_by_number(cls, order_number):
        return ServiceClient.get(f"{cls.BASE_URL}/api/orders/number/{order_number}/")

    @classmethod
    def get_all_orders(cls):
        return ServiceClient.get(f"{cls.BASE_URL}/api/orders/")

    @classmethod
    def update_order_status(cls, order_id, new_status):
        return ServiceClient.put(f"{cls.BASE_URL}/api/orders/{order_id}/", {'status': new_status})


class CommentRateService:
    BASE_URL = getattr(settings, 'COMMENT_RATE_SERVICE_URL', 'http://comment-rate-service:8000')
    
    @classmethod
    def get_book_reviews(cls, book_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/books/{book_id}/comments/")
    
    @classmethod
    def get_book_rating(cls, book_id):
        return ServiceClient.get(f"{cls.BASE_URL}/api/books/{book_id}/rating-summary/")
    
    @classmethod
    def create_review(cls, data):
        return ServiceClient.post(f"{cls.BASE_URL}/api/reviews/", data)


class RecommenderService:
    BASE_URL = getattr(settings, 'RECOMMENDER_SERVICE_URL', 'http://recommender-service:8000')
    
    @classmethod
    def get_recommendations(cls, customer_id, limit=6):
        return ServiceClient.get(
            f"{cls.BASE_URL}/api/recommendations/customer/{customer_id}/",
            params={'limit': limit}
        )
    
    @classmethod
    def get_similar_books(cls, book_id, limit=4):
        return ServiceClient.get(
            f"{cls.BASE_URL}/api/recommendations/book/{book_id}/similar/",
            params={'limit': limit}
        )
    
    @classmethod
    def get_popular_books(cls, limit=6):
        return ServiceClient.get(
            f"{cls.BASE_URL}/api/recommendations/popular/",
            params={'limit': limit}
        )

    @classmethod
    def record_purchase(cls, customer_id, book_id, order_id):
        return ServiceClient.post(f"{cls.BASE_URL}/api/recommendations/record-purchase/", {
            'customer_id': customer_id,
            'book_id': book_id,
            'order_id': order_id,
        })

    @classmethod
    def record_view(cls, book_id, customer_id=None):
        data = {'book_id': book_id}
        if customer_id:
            data['customer_id'] = customer_id
        return ServiceClient.post(f"{cls.BASE_URL}/api/recommendations/record-view/", data)


class PayService:
    BASE_URL = getattr(settings, 'PAY_SERVICE_URL', 'http://pay-service:8000')
    
    @classmethod
    def get_payment_methods(cls):
        result = ServiceClient.get(f"{cls.BASE_URL}/api/payment-methods/")
        if isinstance(result, list):
            return result
        if result and 'results' in result:
            return result['results']
        return result or []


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
            'email': email,
            'password': password
        })
    
    @classmethod
    def create_book(cls, data, staff_id):
        book_data = dict(data)
        book_data['staff_id'] = staff_id
        try:
            response = requests.post(
                f"{cls.BASE_URL}/api/books/",
                json=book_data,
                timeout=30
            )
            return response.json() if response.status_code in [200, 201] else None
        except requests.RequestException:
            return None
    
    @classmethod
    def update_book(cls, book_id, data, staff_id):
        book_data = dict(data)
        book_data['staff_id'] = staff_id
        try:
            response = requests.put(
                f"{cls.BASE_URL}/api/books/{book_id}/",
                json=book_data,
                timeout=30
            )
            return response.json() if response.status_code == 200 else None
        except requests.RequestException:
            return None
    
    @classmethod
    def delete_book(cls, book_id, staff_id):
        try:
            response = requests.delete(
                f"{cls.BASE_URL}/api/books/{book_id}/",
                params={'staff_id': staff_id},
                timeout=30
            )
            return response.status_code in [200, 204]
        except requests.RequestException:
            return False


class CatalogService:
    BASE_URL = getattr(settings, 'CATALOG_SERVICE_URL', 'http://catalog-service:8000')
    
    @classmethod
    def get_categories(cls):
        result = ServiceClient.get(f"{cls.BASE_URL}/api/categories/")
        if result and 'categories' in result:
            return result['categories']
        if isinstance(result, list):
            return result
        return result or []
