from django.urls import path
from .views import CustomerListCreate, CustomerDetail, CustomerLogin, CustomerValidate, AddressListCreate, AddressDetail, SetDefaultAddress

urlpatterns = [
    path('customers/', CustomerListCreate.as_view(), name='customer-list-create'),
    path('customers/<int:pk>/', CustomerDetail.as_view(), name='customer-detail'),
    path('customers/<int:pk>/validate/', CustomerValidate.as_view(), name='customer-validate'),
    path('customers/<int:customer_id>/addresses/', AddressListCreate.as_view(), name='address-list-create'),
    path('customers/<int:customer_id>/addresses/<int:pk>/', AddressDetail.as_view(), name='address-detail'),
    path('customers/<int:customer_id>/addresses/<int:pk>/set-default/', SetDefaultAddress.as_view(), name='set-default-address'),
    path('login/', CustomerLogin.as_view(), name='customer-login'),
]
