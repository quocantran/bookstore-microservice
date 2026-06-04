from django.db import models


class Category(models.Model):
    """Category model for product classification (multi-domain)."""

    DOMAIN_CHOICES = [
        ('BOOK', 'Book'),
        ('ELECTRONICS', 'Electronics'),
        ('FASHION', 'Fashion'),
    ]

    name = models.CharField(max_length=100)
    domain = models.CharField(max_length=20, choices=DOMAIN_CHOICES, default='BOOK')
    description = models.TextField(blank=True, null=True)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'categories'
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.get_domain_display()})"


class Product(models.Model):
    """Base product model for all domains."""

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    price = models.FloatField()
    stock = models.IntegerField(default=0)
    image_url = models.URLField(blank=True, null=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'products'
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    @property
    def domain(self):
        return self.category.domain if self.category else None


class Book(models.Model):
    """Book-specific attributes linked to a Product."""

    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='book_detail')
    author = models.CharField(max_length=255)
    publisher = models.CharField(max_length=255, blank=True, default='')
    isbn = models.CharField(max_length=20, unique=True)
    pages = models.IntegerField(null=True, blank=True)
    language = models.CharField(max_length=50, blank=True, default='Vietnamese')

    class Meta:
        db_table = 'books'

    def __str__(self):
        return f"{self.product.name} by {self.author}"


class Electronics(models.Model):
    """Electronics-specific attributes linked to a Product."""

    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='electronics_detail')
    brand = models.CharField(max_length=100)
    warranty = models.IntegerField(help_text="Warranty in months")
    model_number = models.CharField(max_length=100, blank=True, default='')
    specs = models.JSONField(blank=True, null=True, help_text="Technical specifications as JSON")

    class Meta:
        db_table = 'electronics'
        verbose_name_plural = 'Electronics'

    def __str__(self):
        return f"{self.brand} - {self.product.name}"


class Fashion(models.Model):
    """Fashion-specific attributes linked to a Product."""

    SIZE_CHOICES = [
        ('XS', 'Extra Small'),
        ('S', 'Small'),
        ('M', 'Medium'),
        ('L', 'Large'),
        ('XL', 'Extra Large'),
        ('XXL', 'XXL'),
        ('FREE', 'Free Size'),
    ]

    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='fashion_detail')
    size = models.CharField(max_length=10, choices=SIZE_CHOICES, default='M')
    color = models.CharField(max_length=50)
    material = models.CharField(max_length=100, blank=True, default='')
    gender = models.CharField(max_length=10, choices=[('M', 'Male'), ('F', 'Female'), ('U', 'Unisex')], default='U')

    class Meta:
        db_table = 'fashion'

    def __str__(self):
        return f"{self.product.name} - {self.color} ({self.size})"
