from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views import View
from django.contrib import messages
import json

from .services import (
    BookService, CustomerService, CartService, OrderService,
    CommentRateService, RecommenderService, PayService, ShipService,
    StaffService, CatalogService
)


class HomeView(View):
    """Homepage with featured books and recommendations"""
    
    def get(self, request):
        books = BookService.get_books() or []
        categories = CatalogService.get_categories() or []
        popular = RecommenderService.get_popular_books(limit=6) or {}
        
        # Popular books – fall back to first 6 books when recommender has none
        popular_books = popular.get('popular_books', [])
        if not popular_books and books:
            popular_books = books[:6]
        
        # Get customer recommendations if logged in
        recommendations = []
        customer_id = request.session.get('customer_id')
        if customer_id:
            rec_data = RecommenderService.get_recommendations(customer_id, limit=6)
            if rec_data:
                recommendations = rec_data.get('recommendations', [])
        
        context = {
            'books': books[:12],
            'categories': categories,
            'popular_books': popular_books,
            'recommendations': recommendations,
            'customer': request.session.get('customer'),
        }
        return render(request, 'home.html', context)


class BookListView(View):
    """Browse all books with filters"""
    
    def get(self, request):
        search = request.GET.get('search', '')
        category = request.GET.get('category', '')
        
        books = BookService.get_books(search=search, category=category) or []
        categories = CatalogService.get_categories() or []
        
        context = {
            'books': books,
            'categories': categories,
            'search': search,
            'selected_category': category,
            'customer': request.session.get('customer'),
        }
        return render(request, 'books.html', context)


class BookDetailView(View):
    """Book detail page with reviews and recommendations"""
    
    def get(self, request, book_id):
        book = BookService.get_book(book_id)
        if not book:
            messages.error(request, 'Không tìm thấy sách')
            return redirect('home')
        
        # Record view event for recommendations
        customer_id = request.session.get('customer_id')
        RecommenderService.record_view(book_id, customer_id)
        
        rating_data = CommentRateService.get_book_rating(book_id) or {}
        reviews = CommentRateService.get_book_reviews(book_id) or []
        similar = RecommenderService.get_similar_books(book_id, limit=4) or {}
        similar_books = similar.get('similar_books', [])
        
        # Fallback: if no similar books from AI, pick other books as suggestions
        if not similar_books:
            all_books = BookService.get_books() or []
            similar_books = [b for b in all_books if b.get('id') != book_id][:4]
        
        context = {
            'book': book,
            'rating': rating_data,
            'reviews': reviews,
            'similar_books': similar_books,
            'customer': request.session.get('customer'),
        }
        return render(request, 'book_detail.html', context)


class RegisterView(View):
    """Customer registration"""
    
    def get(self, request):
        return render(request, 'register.html')
    
    def post(self, request):
        password = request.POST.get('password', '')
        data = {
            'name': request.POST.get('name'),
            'email': request.POST.get('email'),
            'password': password,
            'confirm_password': request.POST.get('confirm_password', password),
            'phone': request.POST.get('phone', ''),
            'address': request.POST.get('address', ''),
        }
        
        result = CustomerService.register(data)
        if result and result.get('success'):
            messages.success(request, 'Đăng ký thành công! Vui lòng đăng nhập.')
            return redirect('login')
        
        # Extract field-level errors if available
        errors = result.get('errors', {}) if result else {}
        error_msg = 'Đăng ký thất bại. '
        if errors.get('email'):
            error_msg += errors['email'][0]
        elif errors.get('confirm_password'):
            error_msg += errors['confirm_password'][0]
        else:
            error_msg += 'Vui lòng kiểm tra lại thông tin.'
        messages.error(request, error_msg)
        return render(request, 'register.html', {'form_data': data})


class LoginView(View):
    """Customer login"""
    
    def get(self, request):
        return render(request, 'login.html')
    
    def post(self, request):
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        result = CustomerService.login(email, password)
        if result and 'customer' in result:
            request.session['customer_id'] = result['customer']['id']
            request.session['customer'] = result['customer']
            messages.success(request, f"Chào mừng trở lại, {result['customer']['name']}!")
            return redirect('home')
        
        messages.error(request, 'Email hoặc mật khẩu không đúng')
        return render(request, 'login.html')


class LogoutView(View):
    """Customer logout"""
    
    def get(self, request):
        request.session.flush()
        messages.success(request, 'Bạn đã đăng xuất thành công.')
        return redirect('home')


class ProfileView(View):
    """Customer profile page"""

    def get(self, request):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            messages.error(request, 'Vui lòng đăng nhập')
            return redirect('login')
        customer_data = CustomerService.get_customer(customer_id) or {}
        customer = customer_data.get('customer', customer_data) if isinstance(customer_data, dict) else {}
        addresses = CustomerService.get_addresses(customer_id)
        context = {
            'customer': customer,
            'addresses': addresses,
        }
        return render(request, 'profile.html', context)

    def post(self, request):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            return redirect('login')
        data = {
            'name': request.POST.get('name'),
            'phone': request.POST.get('phone', ''),
        }
        result = CustomerService.update_customer(customer_id, data)
        if result and result.get('success'):
            request.session['customer'] = result.get('customer', request.session.get('customer'))
            messages.success(request, 'Cập nhật thông tin thành công!')
        else:
            messages.error(request, 'Cập nhật thất bại')
        return redirect('profile')


class AddressCreateView(View):
    """Create a new address"""

    def post(self, request):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            return redirect('login')
        data = {
            'label': request.POST.get('label', ''),
            'recipient_name': request.POST.get('recipient_name'),
            'phone': request.POST.get('phone'),
            'address_line': request.POST.get('address_line'),
            'city': request.POST.get('city', ''),
            'is_default': request.POST.get('is_default') == 'on',
        }
        result = CustomerService.create_address(customer_id, data)
        if result and result.get('success'):
            messages.success(request, 'Thêm địa chỉ thành công!')
        else:
            messages.error(request, 'Thêm địa chỉ thất bại')
        return redirect('profile')


class AddressDeleteView(View):
    """Delete an address"""

    def post(self, request, address_id):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            return redirect('login')
        CustomerService.delete_address(customer_id, address_id)
        messages.success(request, 'Đã xóa địa chỉ')
        return redirect('profile')


class SetDefaultAddressView(View):
    """Set an address as default"""

    def post(self, request, address_id):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            return redirect('login')
        CustomerService.set_default_address(customer_id, address_id)
        messages.success(request, 'Đã cập nhật địa chỉ mặc định')
        return redirect('profile')


class CartView(View):
    """View and manage cart"""
    
    def get(self, request):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            messages.error(request, 'Vui lòng đăng nhập để xem giỏ hàng')
            return redirect('login')
        
        cart_summary = CartService.get_cart_summary(customer_id) or {}
        
        context = {
            'cart': cart_summary,
            'customer': request.session.get('customer'),
        }
        return render(request, 'cart.html', context)


class AddToCartView(View):
    """Add item to cart"""
    
    def post(self, request, book_id):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            return JsonResponse({'error': 'Vui lòng đăng nhập trước'}, status=401)
        
        quantity = int(request.POST.get('quantity', 1))
        result = CartService.add_item(customer_id, book_id, quantity)
        
        if result:
            return JsonResponse({'success': True, 'message': 'Đã thêm vào giỏ hàng'})
        return JsonResponse({'error': 'Thêm vào giỏ hàng thất bại'}, status=400)


class UpdateCartItemView(View):
    """Update cart item quantity"""
    
    def post(self, request, item_id):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            return JsonResponse({'error': 'Vui lòng đăng nhập trước'}, status=401)
        
        quantity = int(request.POST.get('quantity', 1))
        result = CartService.update_item(customer_id, item_id, quantity)
        
        if result:
            return JsonResponse({'success': True})
        return JsonResponse({'error': 'Cập nhật giỏ hàng thất bại'}, status=400)


class RemoveCartItemView(View):
    """Remove item from cart"""
    
    def post(self, request, item_id):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            return JsonResponse({'error': 'Vui lòng đăng nhập trước'}, status=401)
        
        result = CartService.remove_item(customer_id, item_id)
        
        if result:
            return JsonResponse({'success': True})
        return JsonResponse({'error': 'Xóa sản phẩm thất bại'}, status=400)


class CheckoutView(View):
    """Checkout page"""
    
    def get(self, request):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            messages.error(request, 'Vui lòng đăng nhập để thanh toán')
            return redirect('login')
        
        cart_summary = CartService.get_cart_summary(customer_id) or {}
        shipping_methods = ShipService.get_shipping_methods() or []
        customer = request.session.get('customer', {})
        addresses = CustomerService.get_addresses(customer_id)
        
        context = {
            'cart': cart_summary,
            'shipping_methods': shipping_methods,
            'customer': customer,
            'addresses': addresses,
        }
        return render(request, 'checkout.html', context)
    
    def post(self, request):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            return redirect('login')
        
        customer = request.session.get('customer', {})
        
        # Get address from selected address or manual input
        shipping_address = request.POST.get('shipping_address', customer.get('address', ''))
        recipient_name = request.POST.get('recipient_name', customer.get('name', ''))
        recipient_phone = request.POST.get('recipient_phone', customer.get('phone', ''))
        
        # Check if an address was selected
        selected_address_id = request.POST.get('selected_address')
        if selected_address_id:
            addresses = CustomerService.get_addresses(customer_id)
            for addr in addresses:
                if str(addr.get('id')) == selected_address_id:
                    shipping_address = addr.get('address_line', shipping_address)
                    recipient_name = addr.get('recipient_name', recipient_name)
                    recipient_phone = addr.get('phone', recipient_phone)
                    break
        
        order_data = {
            'customer_id': customer_id,
            'shipping_address': shipping_address,
            'shipping_method': request.POST.get('shipping_method', 'STANDARD').upper(),
            'payment_method': request.POST.get('payment_method', 'COD').upper(),
            'notes': request.POST.get('notes', ''),
            'recipient_name': recipient_name,
            'recipient_phone': recipient_phone,
        }
        
        result = OrderService.create_order(order_data)
        
        order = result.get('order', {}) if result else {}
        if order.get('id'):
            # Record purchase events for recommender
            for item in (order.get('items') or []):
                RecommenderService.record_purchase(
                    customer_id, item.get('book_id'), order['id']
                )
            messages.success(request, f"Đơn hàng #{order.get('order_number', order['id'])} đã đặt thành công!")
            return redirect('order_detail', order_id=order['id'])
        
        messages.error(request, 'Đặt hàng thất bại. Vui lòng thử lại.')
        return redirect('checkout')


class OrderListView(View):
    """View customer orders"""
    
    def get(self, request):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            messages.error(request, 'Vui lòng đăng nhập để xem đơn hàng')
            return redirect('login')
        
        orders_data = OrderService.get_orders(customer_id) or {}
        orders = orders_data.get('orders', []) if isinstance(orders_data, dict) else orders_data
        
        context = {
            'orders': orders,
            'customer': request.session.get('customer'),
        }
        return render(request, 'orders.html', context)


class OrderDetailView(View):
    """View order details"""
    
    def get(self, request, order_id):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            messages.error(request, 'Vui lòng đăng nhập để xem đơn hàng')
            return redirect('login')
        
        order_data = OrderService.get_order(order_id)
        order = order_data.get('order') if isinstance(order_data, dict) else order_data
        if not order:
            messages.error(request, 'Không tìm thấy đơn hàng')
            return redirect('orders')
        
        context = {
            'order': order,
            'customer': request.session.get('customer'),
        }
        return render(request, 'order_detail.html', context)


class WriteReviewView(View):
    """Write a book review"""
    
    def post(self, request, book_id):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            return JsonResponse({'error': 'Please login first'}, status=401)
        
        customer = request.session.get('customer', {})
        
        review_data = {
            'book_id': book_id,
            'customer_id': customer_id,
            'customer_name': customer.get('name', 'Anonymous'),
            'rating': int(request.POST.get('rating', 5)),
            'title': request.POST.get('title', ''),
            'content': request.POST.get('content', ''),
        }
        
        result = CommentRateService.create_review(review_data)
        
        if result:
            messages.success(request, 'Cảm ơn bạn đã đánh giá!')
        else:
            messages.error(request, 'Gửi đánh giá thất bại')
        
        return redirect('book_detail', book_id=book_id)


class TrackOrderView(View):
    """Track shipment by SHIP-XXX or ORD-XXX"""

    def get(self, request):
        query = request.GET.get('tracking', '').strip()
        shipment = None

        if query:
            if query.upper().startswith('SHIP-'):
                # Direct tracking number
                shipment = ShipService.track_shipment(query.upper())
            elif query.upper().startswith('ORD-'):
                # Order number → get order → get tracking
                order_data = OrderService.get_order_by_number(query.upper())
                order = order_data.get('order') if isinstance(order_data, dict) else None
                if order:
                    tracking = order.get('tracking_number', '')
                    if tracking:
                        shipment = ShipService.track_shipment(tracking)
                    else:
                        # Fallback: look up by order id in ship-service
                        shipment = ShipService.track_by_order_id(order['id'])
            else:
                # Try as tracking number directly
                shipment = ShipService.track_shipment(query)

        context = {
            'tracking_number': query,
            'shipment': shipment,
            'customer': request.session.get('customer'),
        }
        return render(request, 'track_order.html', context)


# Staff Views
class StaffLoginView(View):
    """Staff login"""
    
    def get(self, request):
        return render(request, 'staff/login.html')
    
    def post(self, request):
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        result = StaffService.login(email, password)
        if result and 'staff' in result:
            request.session['staff_id'] = result['staff']['id']
            request.session['staff'] = result['staff']
            messages.success(request, f"Chào mừng, {result['staff']['name']}!")
            return redirect('staff_dashboard')
        
        messages.error(request, 'Thông tin đăng nhập không hợp lệ')
        return render(request, 'staff/login.html')


class StaffDashboardView(View):
    """Staff dashboard"""
    
    def get(self, request):
        staff = request.session.get('staff')
        if not staff:
            return redirect('staff_login')
        
        books = BookService.get_books() or []
        
        context = {
            'staff': staff,
            'books': books,
        }
        return render(request, 'staff/dashboard.html', context)


class StaffBookCreateView(View):
    """Staff create book"""
    
    def get(self, request):
        staff = request.session.get('staff')
        if not staff:
            return redirect('staff_login')
        
        categories = CatalogService.get_categories() or []
        
        context = {
            'staff': staff,
            'categories': categories,
            'initial': {},
            'is_edit': False,
        }
        return render(request, 'staff/book_form.html', context)
    
    def post(self, request):
        staff = request.session.get('staff')
        if not staff:
            return redirect('staff_login')
        
        book_data = {
            'title': request.POST.get('title'),
            'author': request.POST.get('author'),
            'description': request.POST.get('description', ''),
            'price': request.POST.get('price'),
            'stock': request.POST.get('stock'),
            'category': request.POST.get('category', ''),
            'isbn': request.POST.get('isbn', ''),
        }
        
        result = StaffService.create_book(book_data, staff['id'])
        
        if result:
            messages.success(request, 'Tạo sách thành công!')
            return redirect('staff_dashboard')
        
        messages.error(request, 'Tạo sách thất bại')
        categories = CatalogService.get_categories() or []
        return render(request, 'staff/book_form.html', {
            'staff': staff,
            'categories': categories,
            'initial': book_data,
            'is_edit': False,
        })


class StaffBookEditView(View):
    """Staff edit book"""
    
    def get(self, request, book_id):
        staff = request.session.get('staff')
        if not staff:
            return redirect('staff_login')
        
        book = BookService.get_book(book_id) or {}
        categories = CatalogService.get_categories() or []
        
        context = {
            'staff': staff,
            'initial': book,
            'categories': categories,
            'is_edit': True,
            'book_id': book_id,
        }
        return render(request, 'staff/book_form.html', context)
    
    def post(self, request, book_id):
        staff = request.session.get('staff')
        if not staff:
            return redirect('staff_login')
        
        book_data = {
            'title': request.POST.get('title'),
            'author': request.POST.get('author'),
            'description': request.POST.get('description', ''),
            'price': request.POST.get('price'),
            'stock': request.POST.get('stock'),
            'category': request.POST.get('category', ''),
        }
        
        result = StaffService.update_book(book_id, book_data, staff['id'])
        
        if result:
            messages.success(request, 'Cập nhật sách thành công!')
            return redirect('staff_dashboard')
        
        messages.error(request, 'Cập nhật sách thất bại')
        categories = CatalogService.get_categories() or []
        return render(request, 'staff/book_form.html', {
            'staff': staff,
            'initial': book_data,
            'categories': categories,
            'is_edit': True,
            'book_id': book_id,
        })


class StaffBookDeleteView(View):
    """Staff delete book"""
    
    def post(self, request, book_id):
        staff = request.session.get('staff')
        if not staff:
            return JsonResponse({'error': 'Unauthorized'}, status=401)
        
        result = StaffService.delete_book(book_id, staff['id'])
        
        if result:
            messages.success(request, 'Xóa sách thành công!')
        else:
            messages.error(request, 'Xóa sách thất bại')
        
        return redirect('staff_dashboard')


class StaffLogoutView(View):
    """Staff logout"""
    
    def get(self, request):
        if 'staff_id' in request.session:
            del request.session['staff_id']
        if 'staff' in request.session:
            del request.session['staff']
        messages.success(request, 'Bạn đã đăng xuất thành công.')
        return redirect('staff_login')


class StaffOrderListView(View):
    """Staff view all orders"""

    def get(self, request):
        staff = request.session.get('staff')
        if not staff:
            return redirect('staff_login')
        orders_data = OrderService.get_all_orders() or {}
        orders = orders_data.get('orders', []) if isinstance(orders_data, dict) else orders_data
        if isinstance(orders, dict):
            orders = []

        status_filter = request.GET.get('status', '')
        if status_filter:
            orders = [o for o in orders if o.get('status') == status_filter]

        context = {
            'staff': staff,
            'orders': orders,
            'status_filter': status_filter,
        }
        return render(request, 'staff/orders.html', context)


class StaffOrderDetailView(View):
    """Staff view order detail and update status"""

    def get(self, request, order_id):
        staff = request.session.get('staff')
        if not staff:
            return redirect('staff_login')
        order_data = OrderService.get_order(order_id)
        order = order_data.get('order') if isinstance(order_data, dict) else order_data
        if not order:
            messages.error(request, 'Không tìm thấy đơn hàng')
            return redirect('staff_orders')

        payment_method = order.get('payment_method', 'COD').upper()
        STATUS_LABELS = {
            'CONFIRMED': {'label': 'Xác nhận', 'btn_class': 'btn-primary', 'icon': 'bi-check-lg'},
            'SHIPPED': {'label': 'Đang giao hàng', 'btn_class': 'btn-info', 'icon': 'bi-truck'},
            'DELIVERED': {'label': 'Đã nhận hàng', 'btn_class': 'btn-success', 'icon': 'bi-box-seam'},
            'PAID': {'label': 'Đã thanh toán', 'btn_class': 'btn-success', 'icon': 'bi-cash-coin'},
            'CANCELLED': {'label': 'Hủy đơn', 'btn_class': 'btn-danger', 'icon': 'bi-x-circle'},
        }
        if payment_method == 'BANK_TRANSFER':
            allowed_transitions = {
                'PAID': ['SHIPPED'],
                'SHIPPED': ['DELIVERED'],
                'DELIVERED': [],
                'CANCELLED': [],
            }
        else:
            allowed_transitions = {
                'PENDING': ['CONFIRMED', 'CANCELLED'],
                'CONFIRMED': ['SHIPPED', 'CANCELLED'],
                'SHIPPED': ['DELIVERED'],
                'DELIVERED': ['PAID'],
                'PAID': [],
                'CANCELLED': [],
            }
        current_status = order.get('status', 'PENDING')
        next_statuses = [
            {'status': s, **STATUS_LABELS.get(s, {'label': s, 'btn_class': 'btn-secondary', 'icon': 'bi-arrow-right'})}
            for s in allowed_transitions.get(current_status, [])
        ]

        context = {
            'staff': staff,
            'order': order,
            'next_statuses': next_statuses,
            'payment_method': payment_method,
        }
        return render(request, 'staff/order_detail.html', context)

    def post(self, request, order_id):
        staff = request.session.get('staff')
        if not staff:
            return redirect('staff_login')
        new_status = request.POST.get('status')
        if new_status:
            result = OrderService.update_order_status(order_id, new_status)
            if result and result.get('success'):
                messages.success(request, f'Trạng thái đơn hàng đã cập nhật thành {new_status}')
            else:
                messages.error(request, 'Cập nhật trạng thái thất bại')
        return redirect('staff_order_detail', order_id=order_id)
