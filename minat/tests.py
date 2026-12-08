from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from katalog.models import Barang
from minat.models import MinatBarang
from transaksi.models import Transaksi


User = get_user_model()


class MinatViewTests(TestCase):
    """Menguji akses, pencatatan, pembatalan, dan daftar minat."""

    @classmethod
    def setUpTestData(cls):
        # Data dasar dipakai bersama oleh pengujian dalam kelas ini.
        cls.penjual = User.objects.create_user(
            username='penjual', password='password-kuat-123'
        )
        cls.pembeli = User.objects.create_user(
            username='pembeli', password='password-kuat-123'
        )
        cls.pembeli_lain = User.objects.create_user(
            username='pembeli-lain', password='password-kuat-123'
        )
        cls.barang = Barang.objects.create(
            penjual=cls.penjual,
            nama='Buku Django',
            kategori=Barang.BUKU,
            jenis=Barang.JUAL,
            kondisi=Barang.BAIK,
            harga=50000,
            foto='barang_photos/buku.jpg',
        )

    def test_tandai_minat_memerlukan_login(self):
        response = self.client.post(
            reverse('minat:tandai_minat', args=[self.barang.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn('/auth/login/', response.url)
        self.assertFalse(MinatBarang.objects.exists())

    def test_tandai_minat_hanya_menerima_post(self):
        self.client.force_login(self.pembeli)

        response = self.client.get(
            reverse('minat:tandai_minat', args=[self.barang.pk])
        )

        self.assertEqual(response.status_code, 405)
        self.assertFalse(MinatBarang.objects.exists())

    def test_pembeli_bisa_menandai_minat(self):
        self.client.force_login(self.pembeli)

        response = self.client.post(
            reverse('minat:tandai_minat', args=[self.barang.pk])
        )

        self.assertRedirects(
            response,
            reverse('katalog:detail_barang', args=[self.barang.pk]),
            fetch_redirect_response=False,
        )
        self.assertTrue(
            MinatBarang.objects.filter(
                barang=self.barang, pembeli=self.pembeli
            ).exists()
        )

    def test_menandai_minat_berulang_tidak_membuat_duplikat(self):
        self.client.force_login(self.pembeli)
        url = reverse('minat:tandai_minat', args=[self.barang.pk])

        self.client.post(url)
        self.client.post(url)

        self.assertEqual(
            MinatBarang.objects.filter(
                barang=self.barang, pembeli=self.pembeli
            ).count(),
            1,
        )

    def test_penjual_tidak_bisa_menandai_minat_barang_sendiri(self):
        self.client.force_login(self.penjual)

        self.client.post(
            reverse('minat:tandai_minat', args=[self.barang.pk])
        )

        self.assertFalse(MinatBarang.objects.exists())

    def test_barang_tidak_tersedia_tidak_bisa_diminati(self):
        self.barang.status = Barang.DALAM_PROSES
        self.barang.save(update_fields=['status'])
        self.client.force_login(self.pembeli)

        self.client.post(
            reverse('minat:tandai_minat', args=[self.barang.pk])
        )

        self.assertFalse(MinatBarang.objects.exists())

    def test_pembeli_bisa_membatalkan_minatnya(self):
        minat = MinatBarang.objects.create(
            barang=self.barang, pembeli=self.pembeli
        )
        self.client.force_login(self.pembeli)

        response = self.client.post(
            reverse('minat:batalkan_minat', args=[self.barang.pk])
        )

        self.assertRedirects(
            response,
            reverse('katalog:detail_barang', args=[self.barang.pk]),
            fetch_redirect_response=False,
        )
        self.assertFalse(MinatBarang.objects.filter(pk=minat.pk).exists())

    def test_pengguna_tidak_bisa_membatalkan_minat_orang_lain(self):
        minat = MinatBarang.objects.create(
            barang=self.barang, pembeli=self.pembeli
        )
        self.client.force_login(self.pembeli_lain)

        self.client.post(
            reverse('minat:batalkan_minat', args=[self.barang.pk])
        )

        self.assertTrue(MinatBarang.objects.filter(pk=minat.pk).exists())

    def test_daftar_peminat_menampilkan_minat_pembeli_dan_penjual(self):
        minat = MinatBarang.objects.create(
            barang=self.barang, pembeli=self.pembeli
        )

        self.client.force_login(self.pembeli)
        response = self.client.get(reverse('minat:daftar_peminat'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['minat_saya']), [minat])

        self.client.force_login(self.penjual)
        response = self.client.get(reverse('minat:daftar_peminat'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['peminat_barang_saya']), [minat])

    def test_daftar_peminat_menyembunyikan_minat_dengan_transaksi_selesai(self):
        minat = MinatBarang.objects.create(
            barang=self.barang, pembeli=self.pembeli
        )
        Transaksi.objects.create(
            barang=self.barang,
            pembeli=self.pembeli,
            status=Transaksi.SELESAI,
        )
        self.client.force_login(self.pembeli)

        response = self.client.get(reverse('minat:daftar_peminat'))

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(minat, response.context['minat_saya'])

    def test_daftar_peminat_memerlukan_login(self):
        response = self.client.get(reverse('minat:daftar_peminat'))

        self.assertEqual(response.status_code, 302)
        self.assertIn('/auth/login/', response.url)


class ProsesTransaksiDariMinatTests(TestCase):
    """Menguji pemilihan peminat oleh penjual untuk membuat transaksi."""

    @classmethod
    def setUpTestData(cls):
        # Siapkan penjual, calon pembeli, barang, dan satu catatan minat.
        cls.penjual = User.objects.create_user(
            username='penjual', password='password-kuat-123'
        )
        cls.pembeli = User.objects.create_user(
            username='pembeli', password='password-kuat-123'
        )
        cls.pengguna_lain = User.objects.create_user(
            username='pengguna-lain', password='password-kuat-123'
        )
        cls.barang = Barang.objects.create(
            penjual=cls.penjual,
            nama='Kursi Belajar',
            kategori=Barang.FURNITUR,
            jenis=Barang.JUAL,
            kondisi=Barang.BAIK,
            harga=100000,
            foto='barang_photos/kursi.jpg',
        )
        cls.minat = MinatBarang.objects.create(
            barang=cls.barang, pembeli=cls.pembeli
        )

    def test_penjual_memproses_minat_membuat_transaksi_dan_mengubah_status(self):
        self.client.force_login(self.penjual)

        response = self.client.post(
            reverse('minat:proses_transaksi', args=[self.minat.pk])
        )

        self.assertRedirects(
            response,
            reverse('transaksi:show_transaction'),
            fetch_redirect_response=False,
        )
        transaksi = Transaksi.objects.get(barang=self.barang)
        self.assertEqual(transaksi.pembeli, self.pembeli)
        self.assertEqual(transaksi.status, Transaksi.DISETUJUI)
        self.barang.refresh_from_db()
        self.assertEqual(self.barang.status, Barang.DALAM_PROSES)

    def test_pengguna_yang_bukan_penjual_tidak_bisa_memproses_minat(self):
        self.client.force_login(self.pengguna_lain)

        response = self.client.post(
            reverse('minat:proses_transaksi', args=[self.minat.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Transaksi.objects.exists())

    def test_barang_yang_sudah_diproses_tidak_membuat_transaksi(self):
        self.barang.status = Barang.DALAM_PROSES
        self.barang.save(update_fields=['status'])
        self.client.force_login(self.penjual)

        self.client.post(
            reverse('minat:proses_transaksi', args=[self.minat.pk])
        )

        self.assertFalse(Transaksi.objects.exists())

    def test_transaksi_aktif_yang_sudah_ada_mencegah_transaksi_baru(self):
        Transaksi.objects.create(
            barang=self.barang,
            pembeli=self.pengguna_lain,
            status=Transaksi.MENUNGGU,
        )
        self.client.force_login(self.penjual)

        self.client.post(
            reverse('minat:proses_transaksi', args=[self.minat.pk])
        )

        self.assertEqual(Transaksi.objects.filter(barang=self.barang).count(), 1)
        self.assertFalse(
            Transaksi.objects.filter(
                barang=self.barang, pembeli=self.pembeli
            ).exists()
        )
        self.barang.refresh_from_db()
        self.assertEqual(self.barang.status, Barang.TERSEDIA)

    def test_memproses_minat_hanya_menerima_post(self):
        self.client.force_login(self.penjual)

        response = self.client.get(
            reverse('minat:proses_transaksi', args=[self.minat.pk])
        )

        self.assertEqual(response.status_code, 405)
        self.assertFalse(Transaksi.objects.exists())


class InteraksiMinatTransaksiTests(TestCase):
    """Bug interaksi modul minat dengan modul transaksi."""

    @classmethod
    def setUpTestData(cls):
        cls.penjual = User.objects.create_user(
            username='penjual', password='password-kuat-123'
        )
        cls.pembeli = User.objects.create_user(
            username='pembeli', password='password-kuat-123'
        )
        cls.pembeli_lain = User.objects.create_user(
            username='pembeli-lain', password='password-kuat-123'
        )
        cls.barang = Barang.objects.create(
            penjual=cls.penjual, nama='Meja Lipat', kategori=Barang.FURNITUR,
            jenis=Barang.JUAL, kondisi=Barang.BAIK, harga=75000,
            foto='barang_photos/meja.jpg',
        )

    def _barang_baru(self, nama):
        return Barang.objects.create(
            penjual=self.penjual, nama=nama, kategori=Barang.BUKU,
            jenis=Barang.JUAL, kondisi=Barang.BAIK, harga=1000,
            foto='barang_photos/x.jpg',
        )

    def test_minat_pada_barang_selesai_tidak_menghabiskan_kuota(self):
        for index in range(3):
            barang = self._barang_baru(f'Selesai {index}')
            MinatBarang.objects.create(barang=barang, pembeli=self.pembeli)
            barang.status = Barang.SELESAI
            barang.save(update_fields=['status'])
        self.client.force_login(self.pembeli)

        self.client.post(reverse('minat:tandai_minat', args=[self.barang.pk]))

        self.assertTrue(MinatBarang.objects.filter(
            barang=self.barang, pembeli=self.pembeli).exists())

    def test_minat_dengan_transaksi_disetujui_tidak_bisa_dibatalkan(self):
        MinatBarang.objects.create(barang=self.barang, pembeli=self.pembeli)
        Transaksi.objects.create(
            barang=self.barang, pembeli=self.pembeli, status=Transaksi.DISETUJUI)
        self.barang.status = Barang.DALAM_PROSES
        self.barang.save(update_fields=['status'])
        self.client.force_login(self.pembeli)

        self.client.post(reverse('minat:batalkan_minat', args=[self.barang.pk]))

        self.assertTrue(MinatBarang.objects.filter(
            barang=self.barang, pembeli=self.pembeli).exists())
        response = self.client.get(reverse('minat:daftar_peminat'))
        self.assertNotContains(response, 'Batalkan Minat')
        self.assertContains(response, 'Lihat Transaksi')

    def test_minat_setelah_transaksi_dibatalkan_bisa_dibatalkan(self):
        MinatBarang.objects.create(barang=self.barang, pembeli=self.pembeli)
        Transaksi.objects.create(
            barang=self.barang, pembeli=self.pembeli, status=Transaksi.DIBATALKAN)
        self.client.force_login(self.pembeli)

        self.client.post(reverse('minat:batalkan_minat', args=[self.barang.pk]))

        self.assertFalse(MinatBarang.objects.filter(
            barang=self.barang, pembeli=self.pembeli).exists())

    def test_pengajuan_menunggu_memberi_petunjuk_ke_transaksi(self):
        minat = MinatBarang.objects.create(barang=self.barang, pembeli=self.pembeli)
        Transaksi.objects.create(
            barang=self.barang, pembeli=self.pembeli_lain, status=Transaksi.MENUNGGU)
        self.client.force_login(self.penjual)

        response = self.client.get(reverse('minat:daftar_peminat'))
        self.assertNotContains(response, 'Pilih &amp; Proses')
        self.assertContains(response, 'Ada Pengajuan Lain')

        response = self.client.post(
            reverse('minat:proses_transaksi', args=[minat.pk]), follow=True)
        self.assertContains(response, 'pembeli-lain')
        self.assertContains(response, 'menunggu konfirmasi')


class HalamanMinatSelarasTests(TestCase):
    """Halaman Minat & Kontak memakai label dan aksi yang sama dengan app."""

    @classmethod
    def setUpTestData(cls):
        cls.penjual = User.objects.create_user(
            username='penjual', password='password-kuat-123'
        )
        cls.pembeli = User.objects.create_user(
            username='pembeli', password='password-kuat-123'
        )
        cls.barang = Barang.objects.create(
            penjual=cls.penjual, nama='Meja Lipat', kategori=Barang.FURNITUR,
            jenis=Barang.JUAL, kondisi=Barang.BAIK, harga=75000,
            foto='barang_photos/meja.jpg',
        )

    def test_batalkan_dari_halaman_minat_kembali_ke_halaman_minat(self):
        MinatBarang.objects.create(barang=self.barang, pembeli=self.pembeli)
        self.client.force_login(self.pembeli)
        tujuan = reverse('minat:daftar_peminat') + '?peran=pembeli'

        response = self.client.post(
            reverse('minat:batalkan_minat', args=[self.barang.pk]),
            {'next': tujuan},
        )

        self.assertRedirects(response, tujuan)

    def test_next_ke_situs_lain_diabaikan(self):
        MinatBarang.objects.create(barang=self.barang, pembeli=self.pembeli)
        self.client.force_login(self.pembeli)

        response = self.client.post(
            reverse('minat:batalkan_minat', args=[self.barang.pk]),
            {'next': 'https://contoh-jahat.com/'},
        )

        self.assertRedirects(
            response, reverse('katalog:detail_barang', args=[self.barang.pk]),
            fetch_redirect_response=False)

    def test_label_dan_tab_awal_sama_dengan_app(self):
        MinatBarang.objects.create(barang=self.barang, pembeli=self.pembeli)

        self.client.force_login(self.pembeli)
        response = self.client.get(reverse('minat:daftar_peminat'))
        self.assertEqual(response.context['peran_awal'], 'pembeli')
        self.assertContains(response, 'Menunggu Penjual')
        self.assertContains(response, 'Batalkan Minat')

        # Penjual tanpa minat sendiri langsung melihat tab peminat.
        self.client.force_login(self.penjual)
        response = self.client.get(reverse('minat:daftar_peminat'))
        self.assertEqual(response.context['peran_awal'], 'penjual')
        self.assertContains(response, 'Menunggu Dipilih')
        self.assertContains(response, 'Pilih &amp; Proses')


class TandaiMinatUrutanCekTests(TestCase):
    """3.3: web dan API memakai urutan cek yang sama (duplikat sebelum kuota)."""

    @classmethod
    def setUpTestData(cls):
        cls.penjual = User.objects.create_user(
            username='penjual', password='password-kuat-123')
        cls.pembeli = User.objects.create_user(
            username='pembeli', password='password-kuat-123')
        cls.barang = [
            Barang.objects.create(
                penjual=cls.penjual, nama=f'Barang {i}', kategori=Barang.BUKU,
                jenis=Barang.JUAL, kondisi=Barang.BAIK, harga=1000,
                foto='barang_photos/x.jpg',
            )
            for i in range(4)
        ]

    def test_tandai_ulang_saat_kuota_penuh_memberi_info_sudah_menandai(self):
        for barang in self.barang[:3]:
            MinatBarang.objects.create(barang=barang, pembeli=self.pembeli)
        self.client.force_login(self.pembeli)

        response = self.client.post(
            reverse('minat:tandai_minat', args=[self.barang[0].pk]), follow=True)
        self.assertContains(response, 'Kamu sudah menandai minat pada barang ini.')
        self.assertNotContains(response, 'lebih dari 3 barang')

        response = self.client.post(
            reverse('minat:tandai_minat', args=[self.barang[3].pk]), follow=True)
        self.assertContains(response, 'Kamu tidak boleh meminati lebih dari 3 barang.')
        self.assertEqual(MinatBarang.objects.filter(pembeli=self.pembeli).count(), 3)
