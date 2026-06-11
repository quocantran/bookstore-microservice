from django.urls import path
from . import views

urlpatterns = [
    # ── Original Recommendations (backward-compatible) ────────────
    path('recommendations/customer/<int:customer_id>/', views.CustomerRecommendationsView.as_view(), name='customer-recommendations'),
    path('recommendations/products/<int:product_id>/similar/', views.SimilarProductsView.as_view(), name='similar-products'),
    path('recommendations/book/<int:product_id>/similar/', views.SimilarProductsView.as_view(), name='similar-books-compat'),
    path('recommendations/popular/', views.PopularProductsView.as_view(), name='popular-products'),

    # ── Original Event recording ──────────────────────────────────
    path('recommendations/record-purchase/', views.RecordPurchaseView.as_view(), name='record-purchase'),
    path('recommendations/record-view/', views.RecordView.as_view(), name='record-view'),

    # ── AI Service Endpoints ──────────────────────────────────────
    path('ai/recommend/', views.HybridRecommendView.as_view(), name='ai-recommend'),
    path('ai/chatbot/', views.ChatbotView.as_view(), name='ai-chatbot'),
    path('ai/chatbot/session/user/<int:user_id>/', views.UserChatSessionView.as_view(), name='ai-chatbot-user-session'),
    path('ai/chatbot/history/<str:session_id>/', views.ChatHistoryView.as_view(), name='ai-chat-history'),
    path('ai/record-behavior/', views.RecordBehaviorView.as_view(), name='ai-record-behavior'),
    path('ai/train/', views.TrainModelView.as_view(), name='ai-train'),
    path('ai/seed-behavior/', views.SeedBehaviorView.as_view(), name='ai-seed-behavior'),
    path('ai/status/', views.AIStatusView.as_view(), name='ai-status'),
]
