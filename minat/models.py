import uuid

from django.db import models
from django.conf import settings
from django.utils import timezone

from katalog.models import Barang


class MinatBarang(models.Model):
    """Catatan bahwa seorang pembeli tertarik pada sebuah barang."""

    # UUID menjadi ID publik catatan minat dan tidak dapat diedit pengguna.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Barang yang diminati. Jika barang dihapus, catatan minat ikut terhapus.
    barang = models.ForeignKey(
        Barang,
        on_delete=models.CASCADE,
        related_name='minat',
    )
    # Akun yang menyatakan minat. Jika akun dihapus, minatnya ikut terhapus.
    pembeli = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='minat_barang',
    )
    # Waktu ketika minat pertama kali dicatat.
    dibuat_pada = models.DateTimeField(default=timezone.now)

    class Meta:
        # Nama tabel database yang digunakan untuk menyimpan catatan minat.
        db_table = 'minat_barang'
        # Satu pembeli hanya boleh memiliki satu minat untuk barang yang sama.
        constraints = [
            models.UniqueConstraint(
                fields=['barang', 'pembeli'],
                name='unique_minat_per_pembeli_barang',
            ),
        ]

    def __str__(self):
        # Representasi yang mudah dibaca, misalnya di Django Admin atau log.
        return f'{self.pembeli.username} tertarik pada {self.barang.nama}'
