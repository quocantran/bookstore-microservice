from django.db import models


class ViewEvent(models.Model):
    """Track product view events for trending calculation."""
    customer_id = models.IntegerField(null=True, blank=True)
    product_id = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'view_events'
        ordering = ['-created_at']

    def __str__(self):
        return f"View product {self.product_id} by customer {self.customer_id}"


class PurchaseEvent(models.Model):
    """Track purchase events for collaborative filtering."""
    customer_id = models.IntegerField()
    product_id = models.IntegerField()
    order_id = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'purchase_events'
        ordering = ['-created_at']

    def __str__(self):
        return f"Purchase product {self.product_id} by customer {self.customer_id}"


class UserBehavior(models.Model):
    """
    Unified user behavior log for AI training.
    action: view | click | search | add_to_cart | purchase
    """
    ACTION_CHOICES = [
        ('view', 'View'),
        ('click', 'Click'),
        ('search', 'Search'),
        ('add_to_cart', 'Add to Cart'),
        ('purchase', 'Purchase'),
    ]
    user_id = models.IntegerField()
    product_id = models.IntegerField()
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'user_behaviors'
        ordering = ['timestamp']
        indexes = [
            models.Index(fields=['user_id', 'timestamp']),
        ]

    def __str__(self):
        return f"User {self.user_id} {self.action} product {self.product_id}"


class ChatSession(models.Model):
    """Track chatbot conversations for context."""
    session_id = models.CharField(max_length=64, unique=True)
    user_id = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'chat_sessions'

    def __str__(self):
        return f"Chat session {self.session_id}"


class ChatMessage(models.Model):
    """Individual messages in a chat session."""
    ROLE_CHOICES = [('user', 'User'), ('assistant', 'Assistant')]
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='messages')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'chat_messages'
        ordering = ['created_at']

    def __str__(self):
        return f"[{self.role}] {self.content[:50]}"
