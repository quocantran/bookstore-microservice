"""
API Gateway Views - Pure REST API with JWT Authentication and RBAC.
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
import json

from .jwt_utils import (
    generate_tokens, get_user_from_request, verify_token,
    ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF, ROLE_CUSTOMER
)
from .services import (
    ProductService, CustomerService, CartService, OrderService,
    CommentRateService, ShipService, StaffService, PayService, RecommenderService
)


def require_auth(view_func):
    """Decorator to require authentication."""
    def wrapper(self, request, *args, **kwargs):
        user = get_user_from_request(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        request.user_data = user
        return view_func(self, request, *args, **kwargs)
    return wrapper


def require_role(*roles):
    """Decorator to require specific roles."""
    def decorator(view_func):
        def wrapper(self, request, *args, **kwargs):
            user = get_user_from_request(request)
            if not user:
                return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
            if user.get('role') not in roles:
                return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
            request.user_data = user
            return view_func(self, request, *args, **kwargs)
        return wrapper
    return decorator


# ─── Auth APIs ──────────────────────────────────────────────

class CustomerRegisterView(APIView):
    """POST: Register a new customer."""

    def post(self, request):
        data = request.data
        result = CustomerService.register(data)
        if result and result.get('success'):
            return Response({
                'success': True,
                'message': 'Registration successful'
            }, status=status.HTTP_201_CREATED)
        return Response(
            result or {'error': 'Registration failed'},
            status=status.HTTP_400_BAD_REQUEST
        )


class CustomerLoginView(APIView):
    """POST: Customer login → JWT token."""

    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')

        result = CustomerService.login(email, password)
        if result and 'customer' in result:
            customer = result['customer']
            tokens = generate_tokens(customer, ROLE_CUSTOMER)
            return Response({
                'success': True,
                'user': customer,
                'role': ROLE_CUSTOMER,
                **tokens,
            })
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)


class StaffLoginView(APIView):
    """POST: Staff login → JWT token."""

    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')

        # Check for admin hardcoded account
        if email == 'admin@ecommerce.com' and password == 'admin123':
            admin_data = {'id': 0, 'email': email, 'name': 'Admin'}
            tokens = generate_tokens(admin_data, ROLE_ADMIN)
            return Response({
                'success': True,
                'user': admin_data,
                'role': ROLE_ADMIN,
                **tokens,
            })

        result = StaffService.login(email, password)
        if result and 'staff' in result:
            staff = result['staff']
            # Use the staff's actual role from DB (STAFF or SENIOR_STAFF)
            staff_role = staff.get('role', ROLE_STAFF)
            tokens = generate_tokens(staff, staff_role)
            return Response({
                'success': True,
                'user': staff,
                'role': staff_role,
                **tokens,
            })
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)


class TokenRefreshView(APIView):
    """POST: Refresh access token."""

    def post(self, request):
        refresh_token = request.data.get('refresh_token')
        if not refresh_token:
            return Response({'error': 'Refresh token required'}, status=status.HTTP_400_BAD_REQUEST)

        payload = verify_token(refresh_token)
        if not payload or payload.get('type') != 'refresh':
            return Response({'error': 'Invalid refresh token'}, status=status.HTTP_401_UNAUTHORIZED)

        user_data = {
            'id': payload['user_id'],
            'email': payload['email'],
            'name': payload.get('name', ''),
        }
        tokens = generate_tokens(user_data, payload['role'])
        return Response({
            'success': True,
            **tokens,
        })


class MeView(APIView):
    """GET: Get current user info from JWT."""

    @require_auth
    def get(self, request):
        user = request.user_data
        role = user.get('role')
        user_detail = None

        if role == ROLE_CUSTOMER:
            raw = CustomerService.get_customer(user['user_id'])
            # customer-service may return {'customer': {...}} or {...} directly
            if isinstance(raw, dict):
                user_detail = raw.get('customer', raw) if 'customer' in raw else raw

        elif role in [ROLE_STAFF, ROLE_SENIOR_STAFF, ROLE_ADMIN]:
            if user['user_id'] != 0:
                raw = StaffService.get_staff(user['user_id'])
                if isinstance(raw, dict):
                    user_detail = raw.get('staff', raw) if 'staff' in raw else raw

        # Merge: ensure user_id is always present (frontend needs it)
        result_user = user_detail or user
        if isinstance(result_user, dict) and 'user_id' not in result_user:
            result_user['user_id'] = result_user.get('id', user.get('user_id'))

        return Response({
            'success': True,
            'user': result_user,
            'role': role,
        })


# ─── Product APIs ───────────────────────────────────────────

class ProductListView(APIView):
    """GET: List products (public). POST: Create product (admin/staff)."""

    def get(self, request):
        params = {}
        for key in ['search', 'category', 'domain', 'min_price', 'max_price']:
            val = request.query_params.get(key)
            if val:
                params[key] = val
        products = ProductService.get_products(params)
        return Response({'success': True, 'products': products})

    @require_role(ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF)
    def post(self, request):
        result = ProductService.create_product(request.data)
        if result and isinstance(result, dict) and 'id' in result:
            return Response({'success': True, 'product': result}, status=status.HTTP_201_CREATED)
        return Response(
            {'error': 'Failed to create product', 'details': result},
            status=status.HTTP_400_BAD_REQUEST
        )


class ProductDetailView(APIView):
    """GET: Product detail (public). PUT/DELETE: Admin/Staff only."""

    def get(self, request, product_id):
        product = ProductService.get_product(product_id)
        if not product:
            return Response({'error': 'Product not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'success': True, 'product': product})

    @require_role(ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF)
    def put(self, request, product_id):
        result = ProductService.update_product(product_id, request.data)
        if result:
            return Response({'success': True, 'product': result})
        return Response({'error': 'Failed to update product'}, status=status.HTTP_400_BAD_REQUEST)

    @require_role(ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF)
    def delete(self, request, product_id):
        result = ProductService.delete_product(product_id)
        if result:
            return Response({'success': True, 'message': 'Product deleted'})
        return Response({'error': 'Failed to delete product'}, status=status.HTTP_400_BAD_REQUEST)


# ─── Category APIs ──────────────────────────────────────────

class CategoryListView(APIView):
    """GET: List categories (public). POST: Create category (admin)."""

    def get(self, request):
        params = {}
        domain = request.query_params.get('domain')
        if domain:
            params['domain'] = domain
        categories = ProductService.get_categories(params)
        return Response({'success': True, 'categories': categories})

    @require_role(ROLE_ADMIN)
    def post(self, request):
        result = ProductService.create_category(request.data)
        if result:
            return Response({'success': True, 'category': result}, status=status.HTTP_201_CREATED)
        return Response({'error': 'Failed to create category'}, status=status.HTTP_400_BAD_REQUEST)


class CategoryDetailView(APIView):
    """PUT/DELETE: Admin only."""

    @require_role(ROLE_ADMIN)
    def put(self, request, category_id):
        result = ProductService.update_category(category_id, request.data)
        if result:
            return Response({'success': True, 'category': result})
        return Response({'error': 'Failed to update category'}, status=status.HTTP_400_BAD_REQUEST)

    @require_role(ROLE_ADMIN)
    def delete(self, request, category_id):
        result = ProductService.delete_category(category_id)
        if result:
            return Response({'success': True, 'message': 'Category deleted'})
        return Response({'error': 'Failed to delete category'}, status=status.HTTP_400_BAD_REQUEST)


# ─── Cart APIs ──────────────────────────────────────────────

class CartView(APIView):
    """GET: Get customer's cart. POST: Add item to cart."""

    @require_auth
    def get(self, request):
        customer_id = request.user_data['user_id']
        cart = CartService.get_cart_summary(customer_id) or {}
        return Response({'success': True, 'cart': cart})

    @require_auth
    def post(self, request):
        customer_id = request.user_data['user_id']
        product_id = request.data.get('product_id')
        quantity = int(request.data.get('quantity', 1))
        result = CartService.add_item(customer_id, product_id, quantity)
        if result:
            return Response({'success': True, 'result': result})
        return Response({'error': 'Failed to add to cart'}, status=status.HTTP_400_BAD_REQUEST)


class CartItemView(APIView):
    """PUT: Update cart item. DELETE: Remove cart item."""

    @require_auth
    def put(self, request, item_id):
        customer_id = request.user_data['user_id']
        quantity = int(request.data.get('quantity', 1))
        result = CartService.update_item(customer_id, item_id, quantity)
        if result:
            return Response({'success': True, 'result': result})
        return Response({'error': 'Failed to update cart item'}, status=status.HTTP_400_BAD_REQUEST)

    @require_auth
    def delete(self, request, item_id):
        customer_id = request.user_data['user_id']
        result = CartService.remove_item(customer_id, item_id)
        if result:
            return Response({'success': True, 'message': 'Item removed'})
        return Response({'error': 'Failed to remove item'}, status=status.HTTP_400_BAD_REQUEST)


# ─── Order APIs ─────────────────────────────────────────────

class OrderListView(APIView):
    """GET: List customer's orders. POST: Create order from cart."""

    @require_auth
    def get(self, request):
        user = request.user_data
        if user.get('role') in [ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF]:
            result = OrderService.get_all_orders()
        else:
            result = OrderService.get_orders(user['user_id'])

        orders = result.get('orders', []) if isinstance(result, dict) else result or []
        return Response({'success': True, 'orders': orders})

    @require_auth
    def post(self, request):
        customer_id = request.user_data['user_id']
        order_data = {
            'customer_id': customer_id,
            'shipping_address': request.data.get('shipping_address', ''),
            'shipping_method': request.data.get('shipping_method', 'STANDARD'),
            'payment_method': request.data.get('payment_method', 'COD'),
            'notes': request.data.get('notes', ''),
            'recipient_name': request.data.get('recipient_name', ''),
            'recipient_phone': request.data.get('recipient_phone', ''),
        }
        result = OrderService.create_order(order_data)
        if result and result.get('success'):
            return Response(result, status=status.HTTP_201_CREATED)
        return Response(result or {'error': 'Failed to create order'}, status=status.HTTP_400_BAD_REQUEST)


class OrderDetailView(APIView):
    """GET: Order detail. PUT: Update order status (staff/admin)."""

    @require_auth
    def get(self, request, order_id):
        result = OrderService.get_order(order_id)
        if result:
            return Response({'success': True, 'order': result.get('order', result)})
        return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

    @require_role(ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF)
    def put(self, request, order_id):
        new_status = request.data.get('status')
        result = OrderService.update_order_status(order_id, new_status)
        if result and result.get('success'):
            return Response(result)
        return Response(result or {'error': 'Failed to update order'}, status=status.HTTP_400_BAD_REQUEST)


# ─── Review APIs ────────────────────────────────────────────

class ProductReviewsView(APIView):
    """GET: Get product reviews + my review for pre-fill. POST: Write/update review."""

    def get(self, request, product_id):
        reviews = CommentRateService.get_product_reviews(product_id) or []
        rating_summary = CommentRateService.get_product_rating(product_id) or {}

        # Normalise to list (guard against paginated response)
        if isinstance(reviews, dict):
            reviews = reviews.get('results', reviews.get('reviews', []))

        # If user is authenticated, fetch their existing review for pre-fill
        my_review = None
        user = get_user_from_request(request)
        if user and user.get('user_id'):
            my_review = CommentRateService.get_my_review(product_id, user['user_id'])

        return Response({
            'success':   True,
            'reviews':   reviews,
            'rating':    rating_summary,
            'my_review': my_review,   # None if user has not reviewed yet
        })

    @require_auth
    def post(self, request, product_id):
        user = request.user_data
        review_data = {
            'product_id':    product_id,
            'customer_id':   user['user_id'],
            'customer_name': user.get('name', 'Anonymous'),
            'rating':        int(request.data.get('rating', 5)),
            'title':         request.data.get('title', ''),
            'content':       request.data.get('content', ''),
        }
        result = CommentRateService.create_review(review_data)
        if result and 'error' not in result and 'detail' not in result:
            return Response({'success': True, 'review': result})
        detail = (result or {}).get('error') or (result or {}).get('detail') or 'Comment-rate service unavailable'
        return Response({'error': 'Failed to create review', 'detail': detail},
                        status=status.HTTP_400_BAD_REQUEST)


# ─── Recommendation APIs ────────────────────────────

class PopularRecommendationsView(APIView):
    """GET: Popular recommendations (public)."""

    def get(self, request):
        limit = int(request.query_params.get('limit', 8))
        days = int(request.query_params.get('days', 30))
        data = RecommenderService.get_popular_books(limit=limit, days=days) or {}
        products = []
        if isinstance(data, dict):
            products = data.get('popular_products', data.get('popular_books', []))
        return Response({'success': True, 'popular_products': products, 'popular_books': products})


class CustomerRecommendationsView(APIView):
    """GET: Personalized recommendations for authenticated user."""

    @require_auth
    def get(self, request, customer_id):
        user = request.user_data
        role = user.get('role')

        # Customers can only fetch their own recommendation feed.
        if role == ROLE_CUSTOMER and int(user.get('user_id', -1)) != int(customer_id):
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        limit = int(request.query_params.get('limit', 8))
        data = RecommenderService.get_customer_recommendations(customer_id, limit=limit) or {}
        books = data.get('recommendations', []) if isinstance(data, dict) else []
        return Response({'success': True, 'recommendations': books})


class SimilarRecommendationsView(APIView):
    """GET: Similar products for a product (public)."""

    def get(self, request, product_id):
        limit = int(request.query_params.get('limit', 4))
        data = RecommenderService.get_similar_products(product_id, limit=limit) or {}
        products = []
        if isinstance(data, dict):
            products = data.get('similar_products', data.get('similar_books', []))
        return Response({'success': True, 'similar_products': products, 'similar_books': products})


class RecordProductViewEventView(APIView):
    """POST: Record product view for recommendation feedback loop."""

    def post(self, request):
        product_id = request.data.get('product_id')
        if not product_id:
            return Response({'error': 'product_id is required'}, status=status.HTTP_400_BAD_REQUEST)

        user = get_user_from_request(request)
        customer_id = user.get('user_id') if user and user.get('role') == ROLE_CUSTOMER else None

        result = RecommenderService.record_view(product_id=product_id, customer_id=customer_id)
        if result and result.get('success'):
            return Response({'success': True}, status=status.HTTP_201_CREATED)
        return Response({'error': 'Failed to record view'}, status=status.HTTP_400_BAD_REQUEST)


# ─── Shipping APIs ──────────────────────────────────────────

class ShippingMethodsView(APIView):
    """GET: List shipping methods (public)."""

    def get(self, request):
        methods = ShipService.get_shipping_methods() or []
        return Response({'success': True, 'methods': methods})


class TrackOrderView(APIView):
    """GET: Track shipment by tracking number or order number."""

    def get(self, request):
        query = request.query_params.get('tracking', '').strip()
        if not query:
            return Response({'error': 'Tracking number required'}, status=status.HTTP_400_BAD_REQUEST)

        shipment = None
        if query.upper().startswith('SHIP-'):
            shipment = ShipService.track_shipment(query.upper())
        elif query.upper().startswith('ORD-'):
            from .services import OrderService as OS
            order_data = OS.get_order(0)  # Try by number
            shipment = ShipService.track_shipment(query)
        else:
            shipment = ShipService.track_shipment(query)

        return Response({'success': True, 'shipment': shipment})


# ─── Profile APIs ───────────────────────────────────────────

class ProfileView(APIView):
    """GET: Get profile. PUT: Update profile."""

    @require_auth
    def get(self, request):
        user = request.user_data
        role = user.get('role')
        user_id = user['user_id']

        if role in [ROLE_STAFF, ROLE_SENIOR_STAFF, ROLE_ADMIN]:
            if user_id != 0:
                raw = StaffService.get_staff(user_id)
                profile = raw.get('staff', raw) if isinstance(raw, dict) and 'staff' in raw else raw
            else:
                profile = user
            return Response({
                'success': True,
                'customer': profile or user,
                'addresses': [],
            })
        else:
            customer = CustomerService.get_customer(user_id)
            addresses = CustomerService.get_addresses(user_id)
            return Response({
                'success': True,
                'customer': customer.get('customer', customer) if isinstance(customer, dict) else customer,
                'addresses': addresses,
            })

    @require_auth
    def put(self, request):
        user = request.user_data
        role = user.get('role')
        user_id = user['user_id']

        if role in [ROLE_STAFF, ROLE_SENIOR_STAFF, ROLE_ADMIN] and user_id != 0:
            result = StaffService.update_staff(user_id, request.data)
            # staff-service returns the staff object directly (not wrapped in {success: True, ...})
            updated = result if isinstance(result, dict) else {}
            if updated and 'id' in updated:
                new_tokens = generate_tokens(updated, role)
                return Response({
                    'success': True,
                    'access_token': new_tokens['access_token'],
                    'user': {
                        'user_id': updated.get('id'),
                        'email':   updated.get('email'),
                        'name':    updated.get('name'),
                        'phone':   updated.get('phone', ''),
                        'role':    role,
                    },
                })
            return Response(result or {'error': 'Update failed'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            result = CustomerService.update_customer(user_id, request.data)
            if result and result.get('success'):
                updated_customer = result.get('customer', {})
                new_tokens = generate_tokens(updated_customer, ROLE_CUSTOMER)
                return Response({
                    **result,
                    'access_token': new_tokens['access_token'],
                    'user': {
                        'user_id':  updated_customer.get('id'),
                        'email':    updated_customer.get('email'),
                        'name':     updated_customer.get('name'),
                        'phone':    updated_customer.get('phone'),
                        'address':  updated_customer.get('address'),
                        'role':     ROLE_CUSTOMER,
                    },
                })
            return Response(result or {'error': 'Update failed'}, status=status.HTTP_400_BAD_REQUEST)


class AddressListView(APIView):
    """GET: List addresses. POST: Create address."""

    @require_auth
    def get(self, request):
        customer_id = request.user_data['user_id']
        addresses = CustomerService.get_addresses(customer_id)
        return Response({'success': True, 'addresses': addresses})

    @require_auth
    def post(self, request):
        customer_id = request.user_data['user_id']
        result = CustomerService.create_address(customer_id, request.data)
        if result and result.get('success'):
            return Response(result, status=status.HTTP_201_CREATED)
        return Response(result or {'error': 'Failed to create address'}, status=status.HTTP_400_BAD_REQUEST)


class AddressDetailView(APIView):
    """DELETE: Delete address. POST: Set default."""

    @require_auth
    def delete(self, request, address_id):
        customer_id = request.user_data['user_id']
        CustomerService.delete_address(customer_id, address_id)
        return Response({'success': True, 'message': 'Address deleted'})

    @require_auth
    def post(self, request, address_id):
        customer_id = request.user_data['user_id']
        CustomerService.set_default_address(customer_id, address_id)
        return Response({'success': True, 'message': 'Default address updated'})


# ─── Admin APIs ─────────────────────────────────────────────

class AdminCustomerListView(APIView):
    """GET: List all customers (admin and staff)."""

    @require_role(ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF)
    def get(self, request):
        from .services import ServiceClient
        result = ServiceClient.get(f"{CustomerService.BASE_URL}/api/customers/")
        customers = result.get('customers', []) if isinstance(result, dict) else result or []
        return Response({'success': True, 'customers': customers})


class AdminCustomerDetailView(APIView):
    """GET: Get customer detail (admin and staff)."""

    @require_role(ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF)
    def get(self, request, customer_id):
        result = CustomerService.get_customer(customer_id)
        if not result:
            return Response({'error': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)
        customer = result.get('customer', result) if isinstance(result, dict) else result
        # Also fetch addresses
        addresses = CustomerService.get_addresses(customer_id)
        return Response({'success': True, 'customer': customer, 'addresses': addresses})


class AdminStaffListView(APIView):
    """GET: List all staff. POST: Create staff (admin only)."""

    @require_role(ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF)
    def get(self, request):
        from .services import ServiceClient
        result = ServiceClient.get(f"{StaffService.BASE_URL}/api/staff/")
        staff_list = result if isinstance(result, list) else (result.get('staff', []) if isinstance(result, dict) else [])
        return Response({'success': True, 'staff': staff_list})

    @require_role(ROLE_ADMIN, ROLE_SENIOR_STAFF)
    def post(self, request):
        from .services import ServiceClient
        result = ServiceClient.post(f"{StaffService.BASE_URL}/api/staff/", request.data)
        if result and isinstance(result, dict) and 'id' in result:
            return Response({'success': True, 'staff': result}, status=status.HTTP_201_CREATED)
        return Response(
            {'error': 'Failed to create staff', 'details': result},
            status=status.HTTP_400_BAD_REQUEST
        )


class AdminStaffDetailView(APIView):
    """GET: Get staff detail. DELETE: Delete staff (admin only)."""

    @require_role(ROLE_ADMIN, ROLE_STAFF, ROLE_SENIOR_STAFF)
    def get(self, request, staff_id):
        result = StaffService.get_staff(staff_id)
        if not result:
            return Response({'error': 'Staff not found'}, status=status.HTTP_404_NOT_FOUND)
        staff = result.get('staff', result) if isinstance(result, dict) and 'staff' in result else result
        return Response({'success': True, 'staff': staff})

    @require_role(ROLE_ADMIN, ROLE_SENIOR_STAFF)
    def delete(self, request, staff_id):
        from .services import ServiceClient
        success = ServiceClient.delete(f"{StaffService.BASE_URL}/api/staff/{staff_id}/")
        if success:
            return Response({'success': True, 'message': 'Staff deleted'})
        return Response({'error': 'Failed to delete staff'}, status=status.HTTP_400_BAD_REQUEST)


# ─── Payment APIs ────────────────────────────────────────────

class PaymentView(APIView):
    """POST: Create a payment record (used for legacy orders without payment)."""

    @require_auth
    def post(self, request):
        user = request.user_data
        data = request.data
        result = PayService.create_payment(
            order_id=data.get('order_id'),
            customer_id=data.get('customer_id', user.get('user_id')),
            amount=data.get('amount'),
        )
        if result and result.get('success'):
            return Response(result, status=status.HTTP_201_CREATED)
        return Response(result or {'success': False, 'message': 'Failed to create payment'},
                        status=status.HTTP_400_BAD_REQUEST)


class PaymentByOrderView(APIView):
    """GET: Get payment info for an order."""

    @require_auth
    def get(self, request, order_id):
        result = PayService.get_payment_by_order(order_id)
        if result and result.get('success'):
            return Response(result)
        return Response({'success': False, 'message': 'Payment not found'}, status=status.HTTP_404_NOT_FOUND)


class ConfirmPaymentView(APIView):
    """PUT: User confirms COD payment (order must be DELIVERED)."""

    @require_auth
    def put(self, request, payment_id):
        result = PayService.confirm_payment(payment_id)
        if result and result.get('success'):
            # Also update order status to PAID
            payment = result.get('payment', {})
            order_id = payment.get('order_id')
            if order_id:
                OrderService.update_order_status(order_id, 'PAID')
            return Response(result)
        return Response(result or {'success': False, 'message': 'Failed'}, status=status.HTTP_400_BAD_REQUEST)


class FailPaymentView(APIView):
    """PUT: User cancels COD payment → payment FAILED, order CANCELLED."""

    @require_auth
    def put(self, request, payment_id):
        result = PayService.fail_payment(payment_id)
        if result and result.get('success'):
            # Also update order status to CANCELLED
            payment = result.get('payment', {})
            order_id = payment.get('order_id')
            if order_id:
                OrderService.update_order_status(order_id, 'CANCELLED')
            return Response(result)
        return Response(result or {'success': False, 'message': 'Failed'}, status=status.HTTP_400_BAD_REQUEST)


# ─── AI APIs ────────────────────────────────────────────────
class ChatbotView(APIView):
    """POST: Proxy chatbot requests to RecommenderService."""

    def post(self, request):
        user = getattr(request, 'user_data', None) or get_user_from_request(request)
        data = request.data.copy()
        if data.get('message') and not data.get('query'):
            data['query'] = data.get('message')
        if data.get('session_id') in (None, ''):
            data.pop('session_id', None)
        if user and user.get('user_id'):
            data['user_id'] = user['user_id']

        result = RecommenderService.chatbot(data)
        if result and result.get('response'):
            return Response(result)
        return Response(
            result or {'error': 'Chatbot service timeout or unavailable'},
            status=status.HTTP_504_GATEWAY_TIMEOUT
        )


class ChatHistoryView(APIView):
    """GET: Load chat history for a session."""

    def get(self, request, session_id):
        result = RecommenderService.chat_history(session_id)
        return Response(result or {'messages': []})


class UserChatSessionView(APIView):
    """GET: Get the latest chat session for the authenticated user."""

    def get(self, request):
        user = get_user_from_request(request)
        if not user or not user.get('user_id'):
            return Response({'session_id': None})
        
        result = RecommenderService.get_user_session(user['user_id'])
        return Response(result or {'session_id': None})

