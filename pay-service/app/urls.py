from django.urls import path
from . import views

urlpatterns = [
    path('payments/', views.CreatePaymentView.as_view(), name='create-payment'),
    path('payments/order/<int:order_id>/', views.PaymentByOrderView.as_view(), name='payment-by-order'),
    path('payments/<int:pk>/confirm/', views.ConfirmPaymentView.as_view(), name='confirm-payment'),
    path('payments/<int:pk>/fail/', views.FailPaymentView.as_view(), name='fail-payment'),
]
