from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from katalog.models import Barang
from transaksi.models import Transaksi
from .models import MinatBarang
from .queries import (
    PESAN_BATAL_DITOLAK,
    daftar_minat_aktif,
    pesan_transaksi_aktif_barang,
    transaksi_aktif_pembeli,
)
from .tampilan import BATAS_MINAT, FILTER_STATUS, siapkan_kartu


def _redirect_next_atau(request, *args, **kwargs):
    """Kembali ke ``next`` (mis. halaman Minat & Kontak) bila aman."""
    next_url = request.POST.get('next')
    if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()},
            require_https=request.is_secure()):
        return redirect(next_url)
    return redirect(*args, **kwargs)


@login_required(login_url='/auth/login/')
@require_POST
def tandai_minat(request, barang_id):
    """Catat minat pengguna pada barang yang masih tersedia."""
    # Jika ID tidak cocok dengan barang yang ada, hentikan dengan respons 404.
    barang = get_object_or_404(Barang, pk=barang_id)

    # Penjual tidak dapat menjadi peminat barang miliknya sendiri.
    if barang.penjual_id == request.user.id:
        messages.error(
            request, 'Kamu tidak bisa menandai minat pada barang sendiri.')
    # Minat baru hanya boleh dicatat saat barang masih tersedia.
    elif barang.status != Barang.TERSEDIA:
        messages.error(request, 'Barang ini sudah tidak tersedia.')
    elif daftar_minat_aktif().filter(pembeli=request.user).count() >= 3:
        messages.error(
            request, 'Kamu tidak boleh meminati lebih dari 3 barang')
    elif MinatBarang.objects.filter(barang=barang, pembeli=request.user).exists():
        messages.info(request, 'Kamu sudah menandai minat pada barang ini.')
    else:
        # get_or_create mencegah catatan ganda untuk pembeli dan barang yang sama.
        _, dibuat = MinatBarang.objects.get_or_create(
            barang=barang,
            pembeli=request.user,
        )
        # Nilai dibuat menunjukkan apakah catatan baru saja berhasil dibuat.
        if dibuat:
            messages.success(
                request, 'Minat kamu berhasil dicatat. Lihat kontak penjual di halaman Minat & Kontak.')
        else:
            messages.info(
                request, 'Kamu sudah menandai minat pada barang ini.')

    return redirect('katalog:detail_barang', pk=barang.pk)


@login_required(login_url='/auth/login/')
@require_POST
def batalkan_minat(request, barang_id):
    """Hapus minat milik pengguna yang sedang login pada barang tertentu."""
    barang = get_object_or_404(Barang, pk=barang_id)
    # Filter berdasarkan pengguna memastikan minat orang lain tidak terhapus.
    minat = MinatBarang.objects.filter(
        barang=barang, pembeli=request.user).first()

    if minat and transaksi_aktif_pembeli(barang, request.user):
        # Menghapus minat di sini akan meninggalkan transaksi menggantung dan
        # barang tetap "dalam proses", jadi arahkan ke halaman Transaksi.
        messages.error(request, PESAN_BATAL_DITOLAK)
    elif minat:
        minat.delete()
        messages.success(request, 'Minat kamu berhasil dibatalkan.')
    else:
        messages.info(request, 'Kamu belum menandai minat pada barang ini.')
    return _redirect_next_atau(request, 'katalog:detail_barang', pk=barang.pk)


@login_required(login_url='/auth/login/')
def daftar_peminat(request):
    """Tampilkan minat pengguna sebagai pembeli dan sebagai penjual."""
    # Daftar barang yang diminati oleh pengguna saat ini sebagai pembeli.
    minat_saya = daftar_minat_aktif().filter(
        pembeli=request.user,
    ).select_related('barang', 'barang__penjual', 'barang__penjual__profile')

    # Daftar pengguna yang tertarik pada barang milik pengguna saat ini.
    peminat_barang_saya = daftar_minat_aktif().filter(
        barang__penjual=request.user,
    ).select_related('barang', 'pembeli', 'pembeli__profile')

    # Setiap kartu diberi label status, catatan, dan aksi yang sama dengan
    # kartu minat di aplikasi mobile (lihat minat/tampilan.py).
    minat_saya = [siapkan_kartu(m, 'pembeli') for m in minat_saya]
    peminat_barang_saya = [
        siapkan_kartu(m, 'penjual') for m in peminat_barang_saya]

    # Tab awal: ?peran=penjual, atau langsung ke peminat bila pengguna belum
    # meminati barang apa pun tetapi barangnya punya peminat.
    peran = request.GET.get('peran')
    if peran not in ('pembeli', 'penjual'):
        peran = 'penjual' if peminat_barang_saya and not minat_saya else 'pembeli'

    return render(request, 'minat/daftar_peminat.html', {
        'brand_name': 'Bakara',
        'minat_saya': minat_saya,
        'peminat_barang_saya': peminat_barang_saya,
        'peran_awal': peran,
        'filter_status': FILTER_STATUS,
        'batas_minat': BATAS_MINAT,
    })


@login_required(login_url='/auth/login/')
@require_POST
def proses_transaksi(request, minat_id):
    """Penjual memilih satu peminat untuk dilanjutkan ke transaksi resmi."""
    # atomic menjaga pembuatan transaksi dan perubahan status barang tetap utuh:
    # jika proses gagal, perubahan database dalam blok ini dibatalkan bersama.
    with transaction.atomic():
        # Pastikan minat memang terkait barang milik penjual yang login.
        minat = get_object_or_404(
            MinatBarang.objects.select_related('barang'),
            pk=minat_id,
            barang__penjual=request.user,
        )
        # Kunci baris barang agar permintaan bersamaan tidak memproses barang
        # yang sama pada waktu yang sama.
        barang = Barang.objects.select_for_update().get(pk=minat.barang_id)
        # Jangan lanjutkan jika barang sudah tidak tersedia.
        if barang.status != Barang.TERSEDIA:
            messages.error(
                request, 'Barang ini sudah diproses atau tidak tersedia.')
        # Cegah transaksi baru jika barang sudah memiliki transaksi aktif, dan
        # beri tahu penjual apa yang harus dilakukan lebih dulu.
        elif (pesan := pesan_transaksi_aktif_barang(barang)):
            messages.error(request, pesan)
        else:
            # Penjual memilih peminat ini: buat transaksi dengan status disetujui.
            Transaksi.objects.create(
                barang=barang,
                pembeli=minat.pembeli,
                status=Transaksi.DISETUJUI,
            )
            # Tandai barang sedang diproses agar tidak dipilih untuk transaksi lain.
            barang.status = Barang.DALAM_PROSES
            barang.save(update_fields=['status', 'diperbarui_pada'])
            messages.success(
                request, f'{minat.pembeli.username} dipilih. Transaksi resmi sudah dibuat.')
    # Arahkan pengguna ke halaman daftar/transaksi setelah seluruh pemeriksaan.
    return redirect('transaksi:show_transaction')
