"""Nonaktifkan akun sendiri (soft delete), dipakai halaman web dan API mobile."""
from django.db import transaction
from django.db.models import Q
from rest_framework.authtoken.models import Token

from authentication.models import User
from katalog.models import Barang
from minat.models import MinatBarang
from transaksi.models import Transaksi

SUCCESS_MESSAGE = 'Akun kamu sudah dinonaktifkan.'
INACTIVE_MESSAGE = 'Akun ini sudah dinonaktifkan.'


def is_deactivated(username, password):
    """True hanya jika password benar, supaya status akun orang lain tidak bocor."""
    user = User.objects.filter(username=username, is_active=False).first()
    return user is not None and user.check_password(password)


def deactivate_account(user, confirm):
    """Mengembalikan (status HTTP, pesan). Riwayat transaksi & ulasan tetap ada."""
    if confirm != user.username:
        return 400, 'Ketik username kamu untuk konfirmasi.'
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        if Transaksi.objects.filter(
            Q(pembeli=user) | Q(barang__penjual=user),
            status__in=[Transaksi.MENUNGGU, Transaksi.DISETUJUI],
        ).exists():
            return 409, 'Selesaikan atau batalkan transaksi yang masih berjalan dulu.'
        if Barang.objects.filter(penjual=user).exclude(status=Barang.SELESAI).exists():
            return 409, 'Hapus dulu barang kamu yang masih tampil di katalog.'
        # Kontaknya tidak perlu lagi terlihat oleh pemilik barang yang diminati.
        MinatBarang.objects.filter(pembeli=user).delete()
        Token.objects.filter(user=user).delete()
        user.is_active = False
        user.save(update_fields=['is_active'])
    return 200, SUCCESS_MESSAGE
