import uuid
from django.conf import settings
from django.db import models, transaction
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver
from django.utils import timezone

MAX_FOTO_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_FORMATS = ('JPEG', 'PNG', 'WEBP')
MAX_IMAGE_DIMENSION = 6000  # px (mencegah decompression bomb)
MAX_HARGA = 2_000_000_000  # aman untuk 32-bit signed int PostgreSQL


class BarangQuerySet(models.QuerySet):
    def tersedia(self):
        return self.filter(status=self.model.TERSEDIA).select_related('penjual__profile')

    def visible_for(self, user):
        """Barang yang boleh tampil di katalog umum: TERSEDIA & DALAM_PROSES milik user."""
        if user and user.is_authenticated:
            return self.filter(
                Q(status=self.model.TERSEDIA)
                | Q(penjual=user, status=self.model.DALAM_PROSES)
            ).select_related('penjual__profile')
        return self.tersedia()

    def filter_katalog(self, kategori=None, jenis=None, search_query=None, sort=None):
        qs = self
        valid_kategori = {choice[0] for choice in self.model.KATEGORI_CHOICES}
        valid_jenis = {choice[0] for choice in self.model.JENIS_CHOICES}

        if kategori and kategori in valid_kategori:
            qs = qs.filter(kategori=kategori)
        if jenis and jenis in valid_jenis:
            qs = qs.filter(jenis=jenis)
        if search_query:
            qs = qs.filter(Q(nama__icontains=search_query) | Q(deskripsi__icontains=search_query))

        sort_map = {
            '-dibuat_pada': '-dibuat_pada',
            'dibuat_pada': 'dibuat_pada',
            'harga': F('harga').asc(nulls_first=True),
            '-harga': F('harga').desc(nulls_last=True),
            'nama': Lower('nama'),
        }
        return qs.order_by(sort_map.get(sort, '-dibuat_pada'))


class Barang(models.Model):
    # Pilihan Jenis Transaksi
    JUAL = 'jual'
    PINJAM = 'pinjam'
    DONASI = 'donasi'
    JENIS_CHOICES = [
        (JUAL, 'Dijual'),
        (PINJAM, 'Dipinjamkan'),
        (DONASI, 'Didonasikan'),
    ]

    # Pilihan Kategori
    BUKU = 'buku'
    ELEKTRONIK = 'elektronik'
    PAKAIAN = 'pakaian'
    FURNITUR = 'furnitur'
    ALAT_TULIS = 'alat_tulis'
    KEBUTUHAN_KOS = 'kebutuhan_kos'
    OLAHRAGA = 'olahraga'
    LAINNYA = 'lainnya'
    KATEGORI_CHOICES = [
        (BUKU, 'Buku & Alat Belajar'),
        (ELEKTRONIK, 'Elektronik & Gadget'),
        (PAKAIAN, 'Pakaian & Aksesoris'),
        (FURNITUR, 'Furnitur & Dekorasi'),
        (ALAT_TULIS, 'Alat Tulis & Kantor'),
        (KEBUTUHAN_KOS, 'Kebutuhan Kos'),
        (OLAHRAGA, 'Olahraga & Hobi'),
        (LAINNYA, 'Lainnya'),
    ]

    # Pilihan Kondisi Barang
    BARU = 'baru'
    BAIK = 'baik'
    LAYAK_PAKAI = 'layak_pakai'
    KONDISI_CHOICES = [
        (BARU, 'Baru / Belum Dipakai'),
        (BAIK, 'Baik (sedikit bekas)'),
        (LAYAK_PAKAI, 'Layak Pakai (bekas, tapi oke)'),
    ]

    # Pilihan Status Listing
    TERSEDIA = 'tersedia'
    DALAM_PROSES = 'dalam_proses'
    SELESAI = 'selesai'
    STATUS_CHOICES = [
        (TERSEDIA, 'Tersedia'),
        (DALAM_PROSES, 'Dalam Proses'),
        (SELESAI, 'Selesai / Sudah Diambil'),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text='ID unik barang (UUID).'
    )
    penjual = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='barang_listing',
        verbose_name='Penjual / Pemberi'
    )
    nama = models.CharField('Nama Barang', max_length=120)
    deskripsi = models.TextField('Deskripsi', blank=True)
    kategori = models.CharField('Kategori', max_length=20, choices=KATEGORI_CHOICES, default=LAINNYA)
    jenis = models.CharField('Jenis Transaksi', max_length=10, choices=JENIS_CHOICES, default=JUAL)
    kondisi = models.CharField('Kondisi', max_length=15, choices=KONDISI_CHOICES, default=BAIK)
    status = models.CharField('Status', max_length=15, choices=STATUS_CHOICES, default=TERSEDIA)
    harga = models.PositiveIntegerField(
        'Harga (Rp)',
        null=True,
        blank=True,
        help_text='Kosongkan jika gratis atau untuk barang yang dipinjamkan/didonasikan.'
    )
    lokasi = models.CharField(
        'Lokasi Pengambilan',
        max_length=100,
        blank=True,
        help_text='Contoh: Asrama UI, Fakultas Teknik, dll.'
    )
    foto = models.ImageField(
        'Foto Barang',
        upload_to='barang_photos/',
        blank=False,
        null=False,
        help_text='Upload foto barang (wajib, format JPG/PNG/WEBP, maks. 5 MB).'
    )
    dibuat_pada = models.DateTimeField('Dibuat Pada', default=timezone.now)
    diperbarui_pada = models.DateTimeField('Diperbarui Pada', auto_now=True)

    objects = BarangQuerySet.as_manager()

    class Meta:
        db_table = 'katalog_barang'
        ordering = ['-dibuat_pada']
        verbose_name = 'Barang'
        verbose_name_plural = 'Daftar Barang'

    def __str__(self):
        return f'{self.nama} ({self.get_jenis_display()}) — {self.penjual.username}'

    @property
    def foto_url(self):
        if self.foto:
            return self.foto.url
        return ''

    @property
    def harga_display(self):
        if not self.harga:
            return 'Gratis'
        return f'Rp {self.harga:,}'.replace(',', '.')

    @property
    def badge_color_class(self):
        return {
            self.JUAL: 'badge-jual',
            self.PINJAM: 'badge-pinjam',
            self.DONASI: 'badge-donasi',
        }.get(self.jenis, '')

    @property
    def status_color_class(self):
        return {
            self.TERSEDIA: 'status-tersedia',
            self.DALAM_PROSES: 'status-proses',
            self.SELESAI: 'status-selesai',
        }.get(self.status, '')

    def punya_transaksi_terkunci(self):
        """True jika barang punya transaksi aktif (menunggu/disetujui) atau selesai."""
        if not self.pk:
            return False
        if hasattr(self, 'has_locked_trx'):
            return bool(self.has_locked_trx)
        return self.transaksi.filter(
            status__in=['menunggu', 'disetujui', 'selesai']
        ).exists()

    @property
    def bisa_dimodifikasi(self):
        """True jika barang masih TERSEDIA dan belum punya transaksi aktif/selesai."""
        return self.status == self.TERSEDIA and not self.punya_transaksi_terkunci()

    def bisa_diedit_oleh(self, user):
        if not user or not user.is_authenticated:
            return False
        return self.penjual == user or user.is_staff or user.is_superuser

    def bisa_dihapus_oleh(self, user):
        if not user or not user.is_authenticated:
            return False
        return self.penjual == user or user.is_staff or user.is_superuser


def _delete_file_safely(storage, file_name):
    try:
        if file_name and storage.exists(file_name):
            storage.delete(file_name)
    except Exception:
        pass


@receiver(pre_save, sender=Barang)
def _cleanup_old_foto_on_change(sender, instance, **kwargs):
    if not instance.pk:
        return
    try:
        old_foto = Barang.objects.only('foto').get(pk=instance.pk).foto
    except Barang.DoesNotExist:
        return
    new_name = getattr(instance.foto, 'name', None)
    if old_foto and old_foto.name and old_foto.name != new_name:
        storage, old_name = old_foto.storage, old_foto.name
        transaction.on_commit(lambda: _delete_file_safely(storage, old_name))


@receiver(post_delete, sender=Barang)
def _cleanup_foto_on_delete(sender, instance, **kwargs):
    if instance.foto and instance.foto.name:
        storage, old_name = instance.foto.storage, instance.foto.name
        transaction.on_commit(lambda: _delete_file_safely(storage, old_name))