from django.db import models
import uuid


class Payment(models.Model):
    """Payment record — one per order."""

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('SUCCESS', 'Success'),
        ('FAILED', 'Failed'),
    ]

    METHOD_CHOICES = [
        ('COD', 'Cash on Delivery'),
    ]

    transaction_id = models.CharField(max_length=50, unique=True, editable=False)
    order_id = models.IntegerField(unique=True)
    customer_id = models.IntegerField()
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default='COD')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'payments'
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.transaction_id:
            self.transaction_id = f"PAY-{uuid.uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.transaction_id} | Order#{self.order_id} | {self.status}"
