from django.urls import path
from .views import StaffListCreate, StaffDetail, StaffLogin, StaffValidate, StaffManageBook

urlpatterns = [
    path('staff/', StaffListCreate.as_view(), name='staff-list-create'),
    path('staff/<int:pk>/', StaffDetail.as_view(), name='staff-detail'),
    path('staff/<int:pk>/validate/', StaffValidate.as_view(), name='staff-validate'),
    path('login/', StaffLogin.as_view(), name='staff-login'),
    path('books/', StaffManageBook.as_view(), name='staff-manage-book-create'),
    path('books/<int:book_id>/', StaffManageBook.as_view(), name='staff-manage-book-detail'),
]
