from django.db import models


class Staff(models.Model):
    """Staff model for managing staff accounts."""
    
    ROLE_CHOICES = [
        ('STAFF', 'Staff'),
        ('SENIOR_STAFF', 'Senior Staff'),
    ]
    
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='STAFF')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'staff'
        verbose_name = 'Staff'
        verbose_name_plural = 'Staff'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.email})"
