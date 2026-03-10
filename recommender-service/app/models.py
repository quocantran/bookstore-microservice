from django.db import models


class ViewEvent(models.Model):
    """Track book view events for trending calculation."""
    customer_id = models.IntegerField(null=True, blank=True)
    book_id = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'view_events'
        ordering = ['-created_at']

    def __str__(self):
        return f"View book {self.book_id} by customer {self.customer_id}"


class PurchaseEvent(models.Model):
    """Track purchase events for collaborative filtering."""
    customer_id = models.IntegerField()
    book_id = models.IntegerField()
    order_id = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'purchase_events'
        ordering = ['-created_at']

    def __str__(self):
        return f"Purchase book {self.book_id} by customer {self.customer_id}"
