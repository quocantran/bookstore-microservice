from django.urls import path
from .views import StaffListCreate, StaffDetail, StaffLogin, StaffValidate, StaffManageProduct

urlpatterns = [
    path('staff/', StaffListCreate.as_view(), name='staff-list-create'),
    path('staff/<int:pk>/', StaffDetail.as_view(), name='staff-detail'),
    path('staff/<int:pk>/validate/', StaffValidate.as_view(), name='staff-validate'),
    path('login/', StaffLogin.as_view(), name='staff-login'),
    path('products/', StaffManageProduct.as_view(), name='staff-manage-product-create'),
    path('products/<int:product_id>/', StaffManageProduct.as_view(), name='staff-manage-product-detail'),
]
