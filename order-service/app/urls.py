from django.urls import path
from .views import (
    OrderListCreate,
    OrderDetail,
    OrderByNumber,
    CustomerOrders,
)

urlpatterns = [
    path('orders/', OrderListCreate.as_view(), name='order-list-create'),
    path('orders/<int:pk>/', OrderDetail.as_view(), name='order-detail'),
    path('orders/number/<str:order_number>/', OrderByNumber.as_view(), name='order-by-number'),
    path('customers/<int:customer_id>/orders/', CustomerOrders.as_view(), name='customer-orders'),
]
