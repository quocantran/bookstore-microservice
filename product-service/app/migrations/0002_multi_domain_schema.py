import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    """Replace old single 'books' table with multi-domain schema."""

    dependencies = [
        ('app', '0001_initial'),
    ]

    operations = [
        # Drop the old books table first
        migrations.DeleteModel(name='Book'),

        # Create Category
        migrations.CreateModel(
            name='Category',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100)),
                ('domain', models.CharField(
                    choices=[('BOOK', 'Book'), ('ELECTRONICS', 'Electronics'), ('FASHION', 'Fashion')],
                    default='BOOK', max_length=20
                )),
                ('description', models.TextField(blank=True, null=True)),
                ('parent', models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='children', to='app.category'
                )),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={'db_table': 'categories', 'verbose_name_plural': 'Categories', 'ordering': ['name']},
        ),

        # Create Product
        migrations.CreateModel(
            name='Product',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=255)),
                ('description', models.TextField(blank=True, null=True)),
                ('price', models.FloatField()),
                ('stock', models.IntegerField(default=0)),
                ('image_url', models.URLField(blank=True, null=True)),
                ('category', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='products', to='app.category'
                )),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={'db_table': 'products', 'ordering': ['-created_at']},
        ),

        # Create Book (linked to Product)
        migrations.CreateModel(
            name='Book',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('product', models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='book_detail', to='app.product'
                )),
                ('author', models.CharField(max_length=255)),
                ('publisher', models.CharField(blank=True, default='', max_length=255)),
                ('isbn', models.CharField(max_length=20, unique=True)),
                ('pages', models.IntegerField(blank=True, null=True)),
                ('language', models.CharField(blank=True, default='Vietnamese', max_length=50)),
            ],
            options={'db_table': 'books'},
        ),

        # Create Electronics
        migrations.CreateModel(
            name='Electronics',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('product', models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='electronics_detail', to='app.product'
                )),
                ('brand', models.CharField(max_length=100)),
                ('warranty', models.IntegerField(help_text='Warranty in months')),
                ('model_number', models.CharField(blank=True, default='', max_length=100)),
                ('specs', models.JSONField(blank=True, null=True, help_text='Technical specifications as JSON')),
            ],
            options={'db_table': 'electronics', 'verbose_name_plural': 'Electronics'},
        ),

        # Create Fashion
        migrations.CreateModel(
            name='Fashion',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('product', models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='fashion_detail', to='app.product'
                )),
                ('size', models.CharField(
                    choices=[('XS','Extra Small'),('S','Small'),('M','Medium'),('L','Large'),('XL','Extra Large'),('XXL','XXL'),('FREE','Free Size')],
                    default='M', max_length=10
                )),
                ('color', models.CharField(max_length=50)),
                ('material', models.CharField(blank=True, default='', max_length=100)),
                ('gender', models.CharField(
                    choices=[('M','Male'),('F','Female'),('U','Unisex')],
                    default='U', max_length=10
                )),
            ],
            options={'db_table': 'fashion'},
        ),
    ]
