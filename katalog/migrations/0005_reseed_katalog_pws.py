import sys

from django.core.management import call_command
from django.db import migrations


def reseed_katalog_if_empty(apps, schema_editor):
    if 'test' in sys.argv:
        return
    Barang = apps.get_model('katalog', 'Barang')
    if Barang.objects.exists():
        return
    try:
        call_command('seed_katalog')
    except Exception as e:
        print(f"Warning: Seeding via migration skipped/failed: {e}")


class Migration(migrations.Migration):

    dependencies = [
        ('katalog', '0004_auto_seed_pws'),
    ]

    operations = [
        migrations.RunPython(
            reseed_katalog_if_empty,
            reverse_code=migrations.RunPython.noop,
        ),
    ]