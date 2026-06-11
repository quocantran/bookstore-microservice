from django.urls import path
from . import views

urlpatterns = [
    # ── Auth ──────────────────────────────────────
    path('api/auth/register/', views.CustomerRegisterView.as_view(), name='register'),
    path('api/auth/login/', views.CustomerLoginView.as_view(), name='customer-login'),
    path('api/auth/staff-login/', views.StaffLoginView.as_view(), name='staff-login'),
    path('api/auth/refresh/', views.TokenRefreshView.as_view(), name='token-refresh'),
    path('api/auth/me/', views.MeView.as_view(), name='me'),

    # ── Products (public GET, admin/staff POST) ──
    path('api/products/', views.ProductListView.as_view(), name='product-list'),
    path('api/products/<int:product_id>/', views.ProductDetailView.as_view(), name='product-detail'),

    # ── Categories ────────────────────────────────
    path('api/categories/', views.CategoryListView.as_view(), name='category-list'),
    path('api/categories/<int:category_id>/', views.CategoryDetailView.as_view(), name='category-detail'),

    # ── Cart ──────────────────────────────────────
    path('api/cart/', views.CartView.as_view(), name='cart'),
    path('api/cart/<int:item_id>/', views.CartItemView.as_view(), name='cart-item'),

    # ── Orders ────────────────────────────────────
    path('api/orders/', views.OrderListView.as_view(), name='order-list'),
    path('api/orders/<int:order_id>/', views.OrderDetailView.as_view(), name='order-detail'),

    # ── Reviews ───────────────────────────────────
    path('api/products/<int:product_id>/reviews/', views.ProductReviewsView.as_view(), name='product-reviews'),

    # ── Recommendations ───────────────────────────
    path('api/recommendations/popular/', views.PopularRecommendationsView.as_view(), name='popular-recommendations'),
    path('api/recommendations/customer/<int:customer_id>/', views.CustomerRecommendationsView.as_view(), name='customer-recommendations'),
    path('api/recommendations/products/<int:product_id>/similar/', views.SimilarRecommendationsView.as_view(), name='similar-recommendations'),
    path('api/recommendations/record-view/', views.RecordProductViewEventView.as_view(), name='record-product-view-event'),

    # ── Shipping ──────────────────────────────────
    path('api/shipping-methods/', views.ShippingMethodsView.as_view(), name='shipping-methods'),
    path('api/track/', views.TrackOrderView.as_view(), name='track-order'),

    # ── Profile & Addresses ───────────────────────
    path('api/profile/', views.ProfileView.as_view(), name='profile'),
    path('api/addresses/', views.AddressListView.as_view(), name='address-list'),
    path('api/addresses/<int:address_id>/', views.AddressDetailView.as_view(), name='address-detail'),

    # ── Admin ─────────────────────────────────────
    path('api/admin/customers/', views.AdminCustomerListView.as_view(), name='admin-customers'),
    path('api/admin/customers/<int:customer_id>/', views.AdminCustomerDetailView.as_view(), name='admin-customer-detail'),
    path('api/admin/staff/', views.AdminStaffListView.as_view(), name='admin-staff-list'),
    path('api/admin/staff/<int:staff_id>/', views.AdminStaffDetailView.as_view(), name='admin-staff-detail'),

    # ── Payments ──────────────────────────────────────
    path('api/payments/', views.PaymentView.as_view(), name='create-payment'),
    path('api/payments/order/<int:order_id>/', views.PaymentByOrderView.as_view(), name='payment-by-order'),
    path('api/payments/<int:payment_id>/confirm/', views.ConfirmPaymentView.as_view(), name='confirm-payment'),
    path('api/payments/<int:payment_id>/fail/', views.FailPaymentView.as_view(), name='fail-payment'),

    # ── AI ────────────────────────────────────────────
    path('api/ai/chatbot/', views.ChatbotView.as_view(), name='chatbot'),
    path('api/ai/chatbot/session/', views.UserChatSessionView.as_view(), name='chatbot-user-session'),
    path('api/ai/chatbot/history/<str:session_id>/', views.ChatHistoryView.as_view(), name='chat-history'),
]
