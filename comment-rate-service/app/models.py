from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class Rating(models.Model):
    """Book rating model"""
    book_id = models.IntegerField()
    customer_id = models.IntegerField()
    rating = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['book_id', 'customer_id']
        ordering = ['-created_at']

    def __str__(self):
        return f"Book {self.book_id} - {self.rating} stars by Customer {self.customer_id}"


class Comment(models.Model):
    """Book comment/review model"""
    book_id = models.IntegerField()
    customer_id = models.IntegerField()
    customer_name = models.CharField(max_length=255, blank=True)
    title = models.CharField(max_length=255, blank=True)
    content = models.TextField()
    is_approved = models.BooleanField(default=True)
    is_verified_purchase = models.BooleanField(default=False)
    helpful_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Comment on Book {self.book_id} by Customer {self.customer_id}"


class CommentReply(models.Model):
    """Reply to a comment"""
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name='replies')
    customer_id = models.IntegerField(null=True, blank=True)
    staff_id = models.IntegerField(null=True, blank=True)
    responder_name = models.CharField(max_length=255, blank=True)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Reply to Comment {self.comment.id}"


class HelpfulVote(models.Model):
    """Track helpful votes on comments"""
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name='helpful_votes')
    customer_id = models.IntegerField()
    is_helpful = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['comment', 'customer_id']

    def __str__(self):
        return f"Vote on Comment {self.comment.id} by Customer {self.customer_id}"
