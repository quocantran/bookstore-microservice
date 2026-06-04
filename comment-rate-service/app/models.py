from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class Review(models.Model):
    """
    Unified review model — 1 review per customer per product.
    Stores both the star rating and the written comment in a single record.
    Use update_or_create to allow editing; unique_together enforces the 1-per-user rule.
    """
    product_id    = models.IntegerField(db_index=True)
    customer_id   = models.IntegerField(db_index=True)
    customer_name = models.CharField(max_length=255, blank=True)
    rating        = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Star rating 1–5"
    )
    title   = models.CharField(max_length=255, blank=True)
    content = models.TextField(blank=True)
    is_verified_purchase = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [('product_id', 'customer_id')]
        ordering = ['-updated_at']

    def __str__(self):
        return f"Review(product={self.product_id}, customer={self.customer_id}, rating={self.rating})"
