from django.urls import path
from . import views

urlpatterns = [
    # Main CRUD
    path('reviews/',                              views.ReviewListCreate.as_view(),   name='review-list'),
    path('reviews/<int:pk>/',                     views.ReviewDetail.as_view(),        name='review-detail'),

    # My review (for pre-fill): ?product_id=X&customer_id=Y
    path('reviews/my/',                           views.MyReviewView.as_view(),        name='my-review'),

    # Per-product summary & listing
    path('reviews/summary/<int:product_id>/',     views.ProductReviewSummary.as_view(),  name='product-review-summary'),
    path('reviews/bulk-summary/',                 views.ProductsReviewSummary.as_view(), name='products-review-summary'),

    # Customer history
    path('reviews/customer/<int:customer_id>/',   views.CustomerReviewsView.as_view(), name='customer-reviews'),
]
