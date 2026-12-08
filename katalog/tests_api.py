from io import BytesIO
import shutil
import tempfile
import uuid

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from katalog.models import Barang

User = get_user_model()
TEMP_MEDIA_ROOT = tempfile.mkdtemp()


def create_test_image(filename='test_barang.png'):
    file_obj = BytesIO()
    image = Image.new('RGB', (100, 100), color='navy')
    image.save(file_obj, 'PNG')
    file_obj.seek(0)
    return SimpleUploadedFile(filename, file_obj.read(), content_type='image/png')


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class BarangAPITest(APITestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        Barang.objects.all().delete()
        self.penjual = User.objects.create_user(
            username='penjual_ui',
            password='test-password',
        )
        self.pengguna_lain = User.objects.create_user(
            username='mahasiswa_lain',
            password='test-password',
        )
        self.barang = Barang.objects.create(
            penjual=self.penjual,
            nama='Kalkulator Casio FX-991EX',
            deskripsi='Kondisi mulus lengkap dengan tutup',
            kategori=Barang.ELEKTRONIK,
            jenis=Barang.JUAL,
            kondisi=Barang.BAIK,
            harga=150000,
            lokasi='Fasilkom UI',
            foto=create_test_image(),
        )
        self.list_url = reverse('katalog_api:barang-list')
        self.detail_url = reverse('katalog_api:barang-detail', args=[self.barang.id])
        self.status_url = reverse('katalog_api:barang-status', args=[self.barang.id])

        self.valid_payload = {
            'nama': 'Jaket Lab Kimia',
            'deskripsi': 'Ukuran L, dipakai 1 semester',
            'kategori': Barang.PAKAIAN,
            'jenis': Barang.JUAL,
            'kondisi': Barang.BAIK,
            'harga': 75000,
            'lokasi': 'FMIPA UI',
        }

    def test_public_list_and_detail(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]['id'], str(self.barang.id))
        self.assertEqual(response.data[0]['penjual_username'], 'penjual_ui')
        self.assertFalse(response.data[0]['bisa_diedit'])

        detail_response = self.client.get(self.detail_url)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data['nama'], 'Kalkulator Casio FX-991EX')

    def test_search_filter_and_empty_results(self):
        response = self.client.get(self.list_url, {'search': 'casio'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

        empty_response = self.client.get(self.list_url, {'search': 'barang-tidak-ada'})
        self.assertEqual(empty_response.status_code, status.HTTP_200_OK)
        self.assertEqual(empty_response.data, [])

    def test_missing_barang(self):
        url = reverse('katalog_api:barang-detail', args=[uuid.uuid4()])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_guest_and_other_user_permissions(self):
        # Pengunjung anonim tidak boleh menambah barang
        guest_post = self.client.post(
            self.list_url,
            {**self.valid_payload, 'foto': create_test_image('guest.png')},
            format='multipart',
        )
        self.assertEqual(guest_post.status_code, status.HTTP_403_FORBIDDEN)

        # Pengguna login lain tidak boleh mengubah/menghapus barang milik penjual_ui
        self.client.force_authenticate(user=self.pengguna_lain)
        patch_resp = self.client.patch(
            self.detail_url,
            {'nama': 'Diubah Orang Lain'},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_403_FORBIDDEN)

        delete_resp = self.client.delete(self.detail_url)
        self.assertEqual(delete_resp.status_code, status.HTTP_403_FORBIDDEN)

        self.assertEqual(Barang.objects.count(), 1)
        self.barang.refresh_from_db()
        self.assertEqual(self.barang.nama, 'Kalkulator Casio FX-991EX')

    def test_authenticated_user_can_create_barang(self):
        self.client.force_authenticate(user=self.pengguna_lain)
        payload = {**self.valid_payload, 'foto': create_test_image('jaket.png')}
        response = self.client.post(self.list_url, payload, format='multipart')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['penjual_username'], 'mahasiswa_lain')
        self.assertTrue(Barang.objects.filter(pk=response.data['id']).exists())

    def test_validation_errors(self):
        self.client.force_authenticate(user=self.penjual)

        # Nama hanya berisi spasi
        resp_nama = self.client.post(
            self.list_url,
            {**self.valid_payload, 'nama': '   ', 'foto': create_test_image('v1.png')},
            format='multipart',
        )
        self.assertEqual(resp_nama.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('nama', resp_nama.data)

        # Jenis jual tetapi harga 0
        resp_harga = self.client.post(
            self.list_url,
            {**self.valid_payload, 'harga': 0, 'foto': create_test_image('v2.png')},
            format='multipart',
        )
        self.assertEqual(resp_harga.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('harga', resp_harga.data)

        # Berkas foto bukan gambar valid
        fake_file = SimpleUploadedFile('bukan_gambar.txt', b'ini teks biasa', content_type='text/plain')
        resp_foto = self.client.post(
            self.list_url,
            {**self.valid_payload, 'foto': fake_file},
            format='multipart',
        )
        self.assertEqual(resp_foto.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('foto', resp_foto.data)

    def test_owner_patch_put_and_delete(self):
        self.client.force_authenticate(user=self.penjual)

        # PATCH sebagian field
        patch_resp = self.client.patch(
            self.detail_url,
            {'harga': 125000},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.barang.refresh_from_db()
        self.assertEqual(self.barang.harga, 125000)
        self.assertEqual(self.barang.nama, 'Kalkulator Casio FX-991EX')

        # PUT tidak lengkap ditolak (foto wajib pada PUT penuh)
        incomplete_put = self.client.put(
            self.detail_url,
            {'nama': 'Tidak Lengkap'},
            format='json',
        )
        self.assertEqual(incomplete_put.status_code, status.HTTP_400_BAD_REQUEST)

        # PUT lengkap berhasil
        full_put = self.client.put(
            self.detail_url,
            {**self.valid_payload, 'foto': create_test_image('updated.png')},
            format='multipart',
        )
        self.assertEqual(full_put.status_code, status.HTTP_200_OK)

        # DELETE mengembalikan 204 No Content
        delete_resp = self.client.delete(self.detail_url)
        self.assertEqual(delete_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(delete_resp.content, b'')
        self.assertFalse(Barang.objects.filter(pk=self.barang.id).exists())

    def test_update_status_endpoint(self):
        # Orang lain ditolak
        self.client.force_authenticate(user=self.pengguna_lain)
        forbidden_resp = self.client.post(
            self.status_url,
            {'status': Barang.SELESAI},
            format='json',
        )
        self.assertEqual(forbidden_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Pemilik dengan status tidak valid ditolak
        self.client.force_authenticate(user=self.penjual)
        invalid_resp = self.client.post(
            self.status_url,
            {'status': 'status_ngasal'},
            format='json',
        )
        self.assertEqual(invalid_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Pemilik dengan status valid berhasil
        valid_resp = self.client.post(
            self.status_url,
            {'status': Barang.SELESAI},
            format='json',
        )
        self.assertEqual(valid_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(valid_resp.data['status'], Barang.SELESAI)

    def test_update_status_rejects_dalam_proses_and_non_string(self):
        """barang_status menolak set manual 'dalam_proses' dan payload non-string (bukan 500)."""
        self.client.force_authenticate(user=self.penjual)

        resp_brick = self.client.post(
            self.status_url,
            {'status': Barang.DALAM_PROSES},
            format='json',
        )
        self.assertEqual(resp_brick.status_code, status.HTTP_400_BAD_REQUEST)
        self.barang.refresh_from_db()
        self.assertEqual(self.barang.status, Barang.TERSEDIA)

        for bad_payload in [{'status': None}, {'status': 123}, {'status': ['tersedia']}, {'status': True}]:
            resp = self.client.post(self.status_url, bad_payload, format='json')
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_barang_list_does_not_leak_non_tersedia_via_query_params(self):
        """Query param ?status= dan ?penjual= tidak membocorkan barang dalam_proses/selesai milik orang lain."""
        barang_proses = Barang.objects.create(
            penjual=self.penjual,
            nama='Barang Sedang Proses',
            kategori=Barang.BUKU,
            jenis=Barang.DONASI,
            status=Barang.DALAM_PROSES,
            foto=create_test_image('proses_api.png'),
        )
        barang_selesai = Barang.objects.create(
            penjual=self.penjual,
            nama='Barang Sudah Selesai',
            kategori=Barang.BUKU,
            jenis=Barang.DONASI,
            status=Barang.SELESAI,
            foto=create_test_image('selesai_api.png'),
        )

        # Anonim tidak boleh melihat dalam_proses/selesai walau pakai query param
        for params in [
            {'status': Barang.DALAM_PROSES},
            {'status': Barang.SELESAI},
            {'penjual': str(self.penjual.id)},
        ]:
            resp = self.client.get(self.list_url, params)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            returned_ids = {item['id'] for item in resp.data}
            self.assertNotIn(str(barang_proses.id), returned_ids)
            self.assertNotIn(str(barang_selesai.id), returned_ids)

        # User lain yang login juga tidak boleh mengintip barang dalam_proses/selesai milik penjual
        self.client.force_authenticate(user=self.pengguna_lain)
        resp_other = self.client.get(self.list_url, {'penjual': str(self.penjual.id)})
        self.assertEqual(resp_other.status_code, status.HTTP_200_OK)
        other_ids = {item['id'] for item in resp_other.data}
        self.assertNotIn(str(barang_proses.id), other_ids)
        self.assertNotIn(str(barang_selesai.id), other_ids)

        # Pemilik sendiri boleh melihat miliknya saat memfilter ?penjual=<id_sendiri>
        self.client.force_authenticate(user=self.penjual)
        resp_owner = self.client.get(self.list_url, {'penjual': str(self.penjual.id)})
        self.assertEqual(resp_owner.status_code, status.HTTP_200_OK)
        owner_ids = {item['id'] for item in resp_owner.data}
        self.assertIn(str(barang_proses.id), owner_ids)
        self.assertIn(str(barang_selesai.id), owner_ids)

    def test_penjual_invalid_uuid_and_case_insensitive_sort(self):
        """Filter ?penjual= invalid mengembalikan 400 dan ?sort=nama mengurutkan case-insensitive."""
        resp_bad_uuid = self.client.get(self.list_url, {'penjual': 'bukan-uuid'})
        self.assertEqual(resp_bad_uuid.status_code, status.HTTP_400_BAD_REQUEST)

        Barang.objects.create(
            penjual=self.penjual,
            nama='apel hijau',
            kategori=Barang.LAINNYA,
            jenis=Barang.DONASI,
            foto=create_test_image('apel.png'),
        )
        Barang.objects.create(
            penjual=self.penjual,
            nama='Zebra Pen',
            kategori=Barang.ALAT_TULIS,
            jenis=Barang.DONASI,
            foto=create_test_image('zebra.png'),
        )

        resp_sort = self.client.get(self.list_url, {'sort': 'nama'})
        self.assertEqual(resp_sort.status_code, status.HTTP_200_OK)
        names = [item['nama'] for item in resp_sort.data]
        self.assertLess(names.index('apel hijau'), names.index('Zebra Pen'))

    def test_read_only_penjual_cannot_be_forged(self):
        self.client.force_authenticate(user=self.pengguna_lain)
        payload = {
            **self.valid_payload,
            'penjual': self.penjual.id,
            'foto': create_test_image('forged.png'),
        }
        response = self.client.post(self.list_url, payload, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['penjual_username'], 'mahasiswa_lain')

    def test_wrong_method(self):
        self.client.force_authenticate(user=self.penjual)
        response = self.client.delete(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_session_write_without_csrf_is_rejected(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertTrue(client.login(username='penjual_ui', password='test-password'))
        response = client.patch(self.detail_url, {'harga': 100000}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_session_write_with_csrf_succeeds(self):
        client = APIClient(enforce_csrf_checks=True)
        client.login(username='penjual_ui', password='test-password')

        # Ambil token CSRF dari halaman Browsable API
        page = client.get(self.list_url, HTTP_ACCEPT='text/html')
        self.assertEqual(page.status_code, status.HTTP_200_OK)
        token = client.cookies['csrftoken'].value

        response = client.patch(
            self.detail_url,
            {'harga': 100000},
            format='json',
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)