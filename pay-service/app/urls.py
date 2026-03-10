from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('payment-methods', views.PaymentMethodViewSet)
router.register('payments', views.PaymentViewSet)
router.register('refunds', views.RefundViewSet)

urlpatterns = [
    path('', include(router.urls)),
    path('process-payment/', views.ProcessPaymentView.as_view(), name='process-payment'),
    path('request-refund/', views.RequestRefundView.as_view(), name='request-refund'),
    path('status/<str:transaction_id>/', views.PaymentStatusView.as_view(), name='payment-status'),
    path('orders/<int:order_id>/payments/', views.OrderPaymentHistoryView.as_view(), name='order-payments'),
    path('customers/<int:customer_id>/payments/', views.CustomerPaymentsView.as_view(), name='customer-payments'),
]
