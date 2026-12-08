"""Query bersama untuk halaman web dan API minat.

Status transaksi dipakai di beberapa tempat (kuota minat, tombol batalkan,
tombol pilih & proses), jadi aturannya dikumpulkan di sini agar web dan API
selalu sama.
"""
from django.db.models import Exists, OuterRef, Subquery

from katalog.models import Barang
from transaksi.models import Transaksi
from .models import MinatBarang

STATUS_TRANSAKSI_AKTIF = [Transaksi.MENUNGGU, Transaksi.DISETUJUI]


def daftar_minat_aktif():
    """Minat pada barang aktif yang belum menyelesaikan transaksi.

    Hasilnya diberi anotasi:
    - ``transaksi_status``: status transaksi terbaru pasangan barang-pembeli.
    - ``barang_punya_transaksi_aktif``: barang punya transaksi menunggu/disetujui
      (dari pembeli mana pun).
    """
    transaksi_pasangan = Transaksi.objects.filter(
        barang_id=OuterRef('barang_id'),
        pembeli_id=OuterRef('pembeli_id'),
    )
    return MinatBarang.objects.filter(
        barang__status__in=[Barang.TERSEDIA, Barang.DALAM_PROSES],
    ).annotate(
        transaksi_selesai=Exists(
            transaksi_pasangan.filter(status=Transaksi.SELESAI)),
        transaksi_status=Subquery(
            transaksi_pasangan.order_by('-dibuat_pada').values('status')[:1]),
        barang_punya_transaksi_aktif=Exists(Transaksi.objects.filter(
            barang_id=OuterRef('barang_id'),
            status__in=STATUS_TRANSAKSI_AKTIF,
        )),
    ).filter(transaksi_selesai=False)


def transaksi_aktif_pembeli(barang, pembeli):
    """Transaksi menunggu/disetujui milik pembeli ini untuk barang ini."""
    return Transaksi.objects.filter(
        barang=barang, pembeli=pembeli, status__in=STATUS_TRANSAKSI_AKTIF,
    ).first()


def pesan_transaksi_aktif_barang(barang, pembeli=None):
    """Pesan penolakan jika barang sudah punya transaksi aktif, atau None.

    ``pembeli`` adalah peminat yang ingin dipilih penjual. Jika justru dia
    yang sudah mengajukan transaksi, penjual cukup menyetujuinya di halaman
    Transaksi, jadi pesannya dibuat langsung ke situ.
    """
    aktif = Transaksi.objects.filter(
        barang=barang, status__in=STATUS_TRANSAKSI_AKTIF,
    ).select_related('pembeli').order_by('-dibuat_pada').first()
    if aktif is None:
        return None
    if aktif.status == Transaksi.MENUNGGU:
        if pembeli is not None and aktif.pembeli_id == pembeli.pk:
            return (
                f'{aktif.pembeli.username} sudah mengajukan transaksi untuk '
                'barang ini. Setujui pengajuannya di halaman Transaksi.'
            )
        return (
            f'Masih ada pengajuan transaksi dari {aktif.pembeli.username} yang '
            'menunggu konfirmasi. Setujui atau tolak pengajuan itu dulu di '
            'halaman Transaksi sebelum memilih peminat lain.'
        )
    return 'Barang ini sudah memiliki transaksi yang sedang diproses.'


PESAN_BATAL_DITOLAK = (
    'Minat ini sudah punya transaksi aktif. Batalkan transaksinya lewat '
    'halaman Transaksi agar status barang ikut diperbarui.'
)
