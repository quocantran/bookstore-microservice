from django.db import migrations


class Migration(migrations.Migration):
    """
    No-op: columns phone, address, updated_at already exist from 0001_initial.
    """

    dependencies = [
        ('app', '0001_initial'),
    ]

    operations = []
