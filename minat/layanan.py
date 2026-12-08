"""Aksi tulis minat yang dipakai bersama oleh halaman web dan API.

Dengan satu fungsi, urutan pengecekan dan pesan error di web dan API selalu
sama, dan perlindungan dari request paralel cukup ditulis sekali.
"""
from dataclasses import dataclass
from typing import Optional

from django.contrib.auth import get_user_model
from django.db import transaction

from katalog.models import Barang
from .models import MinatBarang
from .queries import daftar_minat_aktif
from .tampilan import BATAS_MINAT

# Hasil tandai_minat().
DIBUAT = 'dibuat'
SUDAH_ADA = 'sudah_ada'
BARANG_SENDIRI = 'barang_sendiri'
TIDAK_TERSEDIA = 'tidak_tersedia'
KUOTA_PENUH = 'kuota_penuh'

PESAN = {
    DIBUAT: ('Minat kamu berhasil dicatat. Lihat kontak penjual di halaman '
             'Minat & Kontak.'),
    SUDAH_ADA: 'Kamu sudah menandai minat pada barang ini.',
    BARANG_SENDIRI: 'Kamu tidak bisa menandai minat pada barang sendiri.',
    TIDAK_TERSEDIA: 'Barang ini sudah tidak tersedia.',
    KUOTA_PENUH: f'Kamu tidak boleh meminati lebih dari {BATAS_MINAT} barang.',
}


@dataclass
class HasilTandai:
    hasil: str
    minat: Optional[MinatBarang] = None

    @property
    def pesan(self):
        return PESAN[self.hasil]


def tandai_minat(barang, user):
    """Catat minat ``user`` pada ``barang`` dengan aman dari request paralel.

    Baris pengguna dikunci agar dua request bersamaan tidak sama-sama lolos
    cek kuota, dan baris barang dikunci agar minat tidak tercatat tepat saat
    penjual memproses barang (proses_transaksi juga mengunci barang).

    Urutan cek: barang sendiri -> barang tidak tersedia -> sudah diminati ->
    kuota penuh. Minat yang sudah ada dicek sebelum kuota, jadi menandai ulang
    barang yang sama saat kuota penuh tetap dijawab "sudah menandai".
    """
    with transaction.atomic():
        get_user_model().objects.select_for_update().filter(pk=user.pk).first()
        barang = Barang.objects.select_for_update().get(pk=barang.pk)

        if barang.penjual_id == user.pk:
            return HasilTandai(BARANG_SENDIRI)
        if barang.status != Barang.TERSEDIA:
            return HasilTandai(TIDAK_TERSEDIA)
        existing = MinatBarang.objects.filter(barang=barang, pembeli=user).first()
        if existing:
            return HasilTandai(SUDAH_ADA, existing)
        if daftar_minat_aktif().filter(pembeli=user).count() >= BATAS_MINAT:
            return HasilTandai(KUOTA_PENUH)
        minat = MinatBarang.objects.create(barang=barang, pembeli=user)
        return HasilTandai(DIBUAT, minat)
