from django.urls import path
from . import views

urlpatterns = [
    # Ratings
    path('ratings/', views.RatingListCreate.as_view(), name='rating-list'),
    path('ratings/<int:pk>/', views.RatingDetail.as_view(), name='rating-detail'),
    
    # Comments
    path('comments/', views.CommentListCreate.as_view(), name='comment-list'),
    path('comments/<int:pk>/', views.CommentDetail.as_view(), name='comment-detail'),
    path('comments/<int:comment_id>/reply/', views.CommentReplyCreate.as_view(), name='comment-reply'),
    path('comments/<int:comment_id>/vote/', views.VoteHelpful.as_view(), name='comment-vote'),
    
    # Combined review
    path('reviews/', views.CreateReview.as_view(), name='create-review'),
    
    # Book-specific endpoints
    path('books/<int:book_id>/rating-summary/', views.BookRatingSummary.as_view(), name='book-rating-summary'),
    path('books/<int:book_id>/comments/', views.BookComments.as_view(), name='book-comments'),
    path('books/ratings/', views.BooksRatingSummary.as_view(), name='books-ratings'),
    
    # Customer reviews
    path('customers/<int:customer_id>/reviews/', views.CustomerReviews.as_view(), name='customer-reviews'),
]
