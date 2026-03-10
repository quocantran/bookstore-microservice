from django.urls import path
from . import views

urlpatterns = [
    # Customer pages
    path('', views.HomeView.as_view(), name='home'),
    path('books/', views.BookListView.as_view(), name='books'),
    path('books/<int:book_id>/', views.BookDetailView.as_view(), name='book_detail'),
    
    # Authentication
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.LoginView.as_view(), name='login'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    
    # Profile & Addresses
    path('profile/', views.ProfileView.as_view(), name='profile'),
    path('profile/addresses/create/', views.AddressCreateView.as_view(), name='address_create'),
    path('profile/addresses/<int:address_id>/delete/', views.AddressDeleteView.as_view(), name='address_delete'),
    path('profile/addresses/<int:address_id>/set-default/', views.SetDefaultAddressView.as_view(), name='set_default_address'),
    
    # Cart
    path('cart/', views.CartView.as_view(), name='cart'),
    path('cart/add/<int:book_id>/', views.AddToCartView.as_view(), name='add_to_cart'),
    path('cart/update/<int:item_id>/', views.UpdateCartItemView.as_view(), name='update_cart_item'),
    path('cart/remove/<int:item_id>/', views.RemoveCartItemView.as_view(), name='remove_cart_item'),
    
    # Checkout & Orders
    path('checkout/', views.CheckoutView.as_view(), name='checkout'),
    path('orders/', views.OrderListView.as_view(), name='orders'),
    path('orders/<int:order_id>/', views.OrderDetailView.as_view(), name='order_detail'),
    path('track/', views.TrackOrderView.as_view(), name='track_order'),
    
    # Reviews
    path('books/<int:book_id>/review/', views.WriteReviewView.as_view(), name='write_review'),
    
    # Staff portal
    path('staff/', views.StaffLoginView.as_view(), name='staff_login'),
    path('staff/dashboard/', views.StaffDashboardView.as_view(), name='staff_dashboard'),
    path('staff/books/create/', views.StaffBookCreateView.as_view(), name='staff_book_create'),
    path('staff/books/<int:book_id>/edit/', views.StaffBookEditView.as_view(), name='staff_book_edit'),
    path('staff/books/<int:book_id>/delete/', views.StaffBookDeleteView.as_view(), name='staff_book_delete'),
    path('staff/orders/', views.StaffOrderListView.as_view(), name='staff_orders'),
    path('staff/orders/<int:order_id>/', views.StaffOrderDetailView.as_view(), name='staff_order_detail'),
    path('staff/logout/', views.StaffLogoutView.as_view(), name='staff_logout'),
]
