from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('app', '0001_initial'),
    ]

    operations = [
        migrations.RenameField(
            model_name='review',
            old_name='book_id',
            new_name='product_id',
        ),
        migrations.AlterUniqueTogether(
            name='review',
            unique_together={('product_id', 'customer_id')},
        ),
    ]
