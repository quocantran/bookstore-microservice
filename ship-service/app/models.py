from django.db import models
import uuid


class ShippingMethod(models.Model):
    """Shipping methods configuration"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    base_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    estimated_days = models.IntegerField(default=3)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} (${self.base_cost})"

    class Meta:
        ordering = ['base_cost']


class Shipment(models.Model):
    """Shipment tracking model"""
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('PICKED_UP', 'Picked Up'),
        ('IN_TRANSIT', 'In Transit'),
        ('OUT_FOR_DELIVERY', 'Out for Delivery'),
        ('DELIVERED', 'Delivered'),
        ('FAILED', 'Failed'),
        ('RETURNED', 'Returned'),
    ]

    tracking_number = models.CharField(max_length=50, unique=True, editable=False)
    order_id = models.IntegerField()
    order_number = models.CharField(max_length=50, blank=True)
    customer_id = models.IntegerField()
    
    # Shipping details
    shipping_method = models.ForeignKey(
        ShippingMethod, 
        on_delete=models.SET_NULL, 
        null=True,
        related_name='shipments'
    )
    shipping_address = models.TextField()
    recipient_name = models.CharField(max_length=255, blank=True, default='')
    recipient_phone = models.CharField(max_length=20, blank=True, default='')
    
    # Status tracking
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    estimated_delivery = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.tracking_number:
            self.tracking_number = f"SHIP-{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.tracking_number} - {self.status}"

    class Meta:
        ordering = ['-created_at']


class ShipmentHistory(models.Model):
    """History/tracking events for a shipment"""
    shipment = models.ForeignKey(
        Shipment, 
        on_delete=models.CASCADE, 
        related_name='history'
    )
    status = models.CharField(max_length=20)
    location = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.shipment.tracking_number} - {self.status} at {self.created_at}"

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Shipment histories'
