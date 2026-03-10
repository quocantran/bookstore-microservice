from django.urls import path
from .views import (
    CartListCreate,
    CartDetail,
    AddCartItem,
    UpdateCartItem,
    CartSummary,
)

urlpatterns = [
    path('carts/', CartListCreate.as_view(), name='cart-list-create'),
    path('carts/<int:customer_id>/', CartDetail.as_view(), name='cart-detail'),
    path('carts/<int:customer_id>/items/', AddCartItem.as_view(), name='add-cart-item'),
    path('carts/<int:customer_id>/items/<int:item_id>/', UpdateCartItem.as_view(), name='update-cart-item'),
    path('carts/<int:customer_id>/summary/', CartSummary.as_view(), name='cart-summary'),
]
