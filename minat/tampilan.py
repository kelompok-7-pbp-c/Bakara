"""Data tampilan kartu di halaman Minat & Kontak.

Label status, catatan, kategori filter, dan tombol aksi di sini sengaja dibuat
sama persis dengan kartu minat di aplikasi mobile (minat_card.dart), supaya
web dan app menampilkan hal yang sama untuk minat yang sama.
"""
from katalog.models import Barang
from transaksi.models import Transaksi

from .queries import STATUS_TRANSAKSI_AKTIF

# Batas minat aktif per pembeli, sama dengan aturan di views/api_views.
BATAS_MINAT = 3

# Pilihan filter status (nilai, label), sama dengan chip status di app.
FILTER_STATUS = [
    ('semua', 'Semua Status'),
    ('tersedia', 'Menunggu Dipilih'),
    ('menunggu', 'Menunggu Konfirmasi'),
    ('proses', 'Dalam Proses'),
]

JENIS_LABEL = {
    Barang.JUAL: 'Jual',
    Barang.PINJAM: 'Pinjam',
    Barang.DONASI: 'Donasi',
}


def siapkan_kartu(minat, peran):
    """Lengkapi ``minat`` dengan atribut ``kartu`` untuk template.

    ``minat`` harus berasal dari ``daftar_minat_aktif()`` agar anotasi
    ``transaksi_status`` dan ``barang_punya_transaksi_aktif`` tersedia.
    ``peran`` adalah ``'pembeli'`` atau ``'penjual'`` dari sisi pengguna.
    """
    pembeli = peran == 'pembeli'
    barang = minat.barang
    status_trx = getattr(minat, 'transaksi_status', None) or ''
    bisa_diproses = (
        not pembeli
        and barang.status == Barang.TERSEDIA
        and not minat.barang_punya_transaksi_aktif
    )
    bisa_dibatalkan = pembeli and status_trx not in STATUS_TRANSAKSI_AKTIF

    keterangan = ''
    if status_trx == Transaksi.MENUNGGU:
        kategori, kelas = 'menunggu', 'status-menunggu'
        label = 'Menunggu Konfirmasi'
        keterangan = (
            'Pengajuanmu menunggu konfirmasi penjual.' if pembeli
            else 'Pengajuan peminat ini menunggu konfirmasimu.'
        )
    elif status_trx == Transaksi.DISETUJUI:
        kategori, kelas = 'proses', 'status-disetujui'
        label = 'Dalam Proses' if pembeli else 'Peminat Terpilih'
        keterangan = (
            'Untuk membatalkan, gunakan halaman Transaksi.' if pembeli
            else 'Lanjutkan serah terima di halaman Transaksi.'
        )
    elif barang.status == Barang.DALAM_PROSES:
        kategori, kelas = 'proses', 'status-netral'
        label = 'Peminat Lain Diproses'
        keterangan = 'Barang sedang diproses dengan peminat lain.'
    elif not pembeli and not bisa_diproses:
        kategori, kelas = 'menunggu', 'status-menunggu'
        label = 'Ada Pengajuan Lain'
        keterangan = (
            'Setujui atau tolak pengajuan yang menunggu sebelum memilih '
            'peminat.'
        )
    else:
        kategori, kelas = 'tersedia', 'status-selesai'
        label = 'Menunggu Penjual' if pembeli else 'Menunggu Dipilih'

    kontak_user = barang.penjual if pembeli else minat.pembeli
    profile = getattr(kontak_user, 'profile', None)
    nama_kontak = (profile.full_name if profile else '') or kontak_user.username

    minat.kartu = {
        'peran': peran,
        'peran_kontak': 'Pemilik' if pembeli else 'Peminat',
        'kategori': kategori,
        'status_label': label,
        'status_kelas': kelas,
        'keterangan': keterangan,
        'jenis_label': JENIS_LABEL.get(barang.jenis, barang.jenis),
        'nama_kontak': nama_kontak,
        'username_kontak': kontak_user.username,
        'whatsapp': profile.whatsapp if profile else '',
        'whatsapp_link': profile.whatsapp_link if profile else '',
        'line_id': profile.line_id if profile else '',
        'bisa_diproses': bisa_diproses,
        'bisa_dibatalkan': bisa_dibatalkan,
        'perlu_ke_transaksi': (
            status_trx in STATUS_TRANSAKSI_AKTIF
            or (not pembeli and not bisa_diproses
                and barang.status == Barang.TERSEDIA)
        ),
    }
    return minat
