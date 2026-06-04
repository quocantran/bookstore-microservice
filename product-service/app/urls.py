from django.urls import path
from .views import (
    CategoryListCreate, CategoryDetail,
    ProductListCreate, ProductDetail,
    ProductStock, ProductValidate,
    ProductDecreaseStock, ProductIncreaseStock,
    BookListCompat,
)

urlpatterns = [
    # Category APIs
    path('categories/', CategoryListCreate.as_view(), name='category-list-create'),
    path('categories/<int:pk>/', CategoryDetail.as_view(), name='category-detail'),

    # Product APIs (new multi-domain)
    path('products/', ProductListCreate.as_view(), name='product-list-create'),
    path('products/<int:pk>/', ProductDetail.as_view(), name='product-detail'),
    path('products/<int:pk>/stock/', ProductStock.as_view(), name='product-stock'),
    path('products/<int:pk>/validate/', ProductValidate.as_view(), name='product-validate'),
    path('products/<int:pk>/decrease-stock/', ProductDecreaseStock.as_view(), name='product-decrease-stock'),
    path('products/<int:pk>/increase-stock/', ProductIncreaseStock.as_view(), name='product-increase-stock'),

    # Backward-compatible book endpoints (for other services)
    path('books/', BookListCompat.as_view(), name='book-list-compat'),
    path('books/<int:pk>/', ProductDetail.as_view(), name='book-detail-compat'),
    path('books/<int:pk>/stock/', ProductStock.as_view(), name='book-stock-compat'),
    path('books/<int:pk>/validate/', ProductValidate.as_view(), name='book-validate-compat'),
    path('books/<int:pk>/decrease-stock/', ProductDecreaseStock.as_view(), name='book-decrease-stock-compat'),
    path('books/<int:pk>/increase-stock/', ProductIncreaseStock.as_view(), name='book-increase-stock-compat'),
]
