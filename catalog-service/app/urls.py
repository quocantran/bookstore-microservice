from django.urls import path
from .views import (
    CategoryListCreate,
    CategoryDetail,
    CategoryBooks,
    PublisherListCreate,
    PublisherDetail,
    AllBooks,
)

urlpatterns = [
    path('categories/', CategoryListCreate.as_view(), name='category-list-create'),
    path('categories/<int:pk>/', CategoryDetail.as_view(), name='category-detail'),
    path('categories/<int:pk>/books/', CategoryBooks.as_view(), name='category-books'),
    path('publishers/', PublisherListCreate.as_view(), name='publisher-list-create'),
    path('publishers/<int:pk>/', PublisherDetail.as_view(), name='publisher-detail'),
    path('books/', AllBooks.as_view(), name='all-books'),
]
