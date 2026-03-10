from django.urls import path
from . import views

urlpatterns = [
    # Recommendations
    path('recommendations/customer/<int:customer_id>/', views.CustomerRecommendationsView.as_view(), name='customer-recommendations'),
    path('recommendations/book/<int:book_id>/similar/', views.SimilarBooksView.as_view(), name='similar-books'),
    path('recommendations/popular/', views.PopularBooksView.as_view(), name='popular-books'),

    # Event recording
    path('recommendations/record-purchase/', views.RecordPurchaseView.as_view(), name='record-purchase'),
    path('recommendations/record-view/', views.RecordView.as_view(), name='record-view'),
]
