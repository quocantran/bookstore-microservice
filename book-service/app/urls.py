from django.urls import path
from .views import (
    BookListCreate,
    BookDetail,
    BookStock,
    BookValidate,
    BookDecreaseStock,
    BookIncreaseStock,
)

urlpatterns = [
    path('books/', BookListCreate.as_view(), name='book-list-create'),
    path('books/<int:pk>/', BookDetail.as_view(), name='book-detail'),
    path('books/<int:pk>/stock/', BookStock.as_view(), name='book-stock'),
    path('books/<int:pk>/validate/', BookValidate.as_view(), name='book-validate'),
    path('books/<int:pk>/decrease-stock/', BookDecreaseStock.as_view(), name='book-decrease-stock'),
    path('books/<int:pk>/increase-stock/', BookIncreaseStock.as_view(), name='book-increase-stock'),
]
