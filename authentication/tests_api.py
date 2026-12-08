import tempfile
from io import BytesIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient, APITestCase

from katalog.models import Barang
from minat.models import MinatBarang
from transaksi.models import Transaksi

from . import login_guard
from .models import Profile

User = get_user_model()
PASSWORD = 'RahasiaUI123!'


class AuthenticationAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('kesya_ui', 'kesya@ui.ac.id', PASSWORD)
        self.register_url = reverse('authentication_api:api_register')
        self.login_url = reverse('authentication_api:api_login')
        self.logout_url = reverse('authentication_api:api_logout')
        self.profile_url = reverse('authentication_api:api_profile')
        self.registration = {
            'username': 'mahasiswa_baru', 'email': 'Mahasiswa.Baru@UI.AC.ID',
            'password': PASSWORD, 'password_confirm': PASSWORD,
            'full_name': 'Mahasiswa Baru UI',
        }
        self.profile_data = {
            'full_name': '  Kesya   Clara Dania ', 'faculty': 'FASILKOM',
            'angkatan': timezone.now().year, 'whatsapp': '+62 812-3456-7890',
            'line_id': 'Kesya.Line',
        }

    def test_register_creates_user_and_single_profile_without_logging_in(self):
        response = self.client.post(self.register_url, self.registration, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data['status'])
        user = User.objects.get(username='mahasiswa_baru')
        self.assertEqual(user.email, 'mahasiswa.baru@ui.ac.id')
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(Profile.objects.filter(user=user).count(), 1)
        self.assertEqual(user.profile.full_name, 'Mahasiswa Baru UI')
        self.assertNotIn('password', response.data['user'])
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_registration_supports_web_password_field_names(self):
        data = dict(self.registration)
        data['password1'] = data.pop('password')
        data['password2'] = data.pop('password_confirm')
        self.assertEqual(self.client.post(self.register_url, data).status_code, 201)

    def test_registration_rejects_invalid_data_without_creating_user(self):
        initial_count = User.objects.count()
        cases = [
            {'email': 'user@gmail.com'}, {'email': 'bad@@ui.ac.id'},
            {'email': 'KESYA@UI.AC.ID'}, {'username': 'KESYA_UI'},
            {'username': 'invalid name'}, {'password_confirm': 'different'},
            {'password': '123', 'password_confirm': '123'},
            {'password': '123456789', 'password_confirm': '123456789'},
            {'full_name': 'A'},
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                response = self.client.post(self.register_url, self.registration | changes, format='json')
                self.assertEqual(response.status_code, 400)
                self.assertFalse(response.data['status'])
                self.assertEqual(User.objects.count(), initial_count)

    def test_login_by_username_and_email_then_logout_clears_session(self):
        for credentials in ({'username': self.user.username}, {'email': 'KESYA@UI.AC.ID'}):
            with self.subTest(credentials=credentials):
                response = self.client.post(self.login_url, credentials | {'password': PASSWORD}, format='json')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data['user']['id'], str(self.user.pk))
                self.assertEqual(self.client.get(self.profile_url).status_code, 200)
                self.assertEqual(self.client.post(self.logout_url).status_code, 200)
                self.assertEqual(self.client.get(self.profile_url).status_code, 403)
                self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_rejects_missing_wrong_and_inactive_credentials(self):
        self.assertEqual(self.client.post(self.login_url, {}, format='json').status_code, 400)
        self.assertEqual(self.client.post(self.login_url, {
            'username': self.user.username, 'password': 'wrong',
        }).status_code, 401)
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.client.post(self.login_url, {
            'username': self.user.username, 'password': PASSWORD,
        }).status_code, 401)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_profile_and_logout_require_authentication(self):
        for method in ('get', 'put', 'patch'):
            self.assertEqual(getattr(self.client, method)(self.profile_url).status_code, 403)
        self.assertEqual(self.client.post(self.logout_url).status_code, 403)

    def test_profile_update_normalizes_data_and_cannot_change_account(self):
        self.client.force_authenticate(self.user)
        response = self.client.patch(self.profile_url, self.profile_data | {
            'id': '00000000-0000-0000-0000-000000000000',
            'username': 'hacked', 'email': 'other@ui.ac.id',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        profile = response.data['profile']
        self.assertEqual(profile['full_name'], 'Kesya Clara Dania')
        self.assertEqual(profile['whatsapp'], '081234567890')
        self.assertEqual(profile['line_id'], 'kesya.line')
        self.assertEqual(profile['whatsapp_link'], 'https://wa.me/6281234567890')
        self.assertTrue(profile['is_complete'])
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'kesya_ui')
        self.assertEqual(self.user.email, 'kesya@ui.ac.id')

    def test_partial_profile_can_be_completed_one_field_at_a_time(self):
        self.client.force_authenticate(self.user)
        response = self.client.patch(self.profile_url, {'full_name': 'Kesya Clara'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['profile']['is_complete'])
        self.assertEqual(self.client.put(self.profile_url, {'full_name': 'Kesya Clara'}, format='json').status_code, 400)
        self.assertEqual(self.client.put(self.profile_url, self.profile_data, format='json').status_code, 200)

    def test_invalid_profile_does_not_change_saved_data(self):
        self.client.force_authenticate(self.user)
        for field, value in (
            ('faculty', 'INVALID'), ('full_name', 'A'), ('full_name', ''),
            ('angkatan', 1949), ('angkatan', timezone.now().year + 1),
            ('angkatan', None), ('whatsapp', 'abc'), ('line_id', 'bad id!'),
        ):
            with self.subTest(field=field, value=value):
                response = self.client.patch(self.profile_url, {field: value}, format='json')
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data['errors'])
        self.user.profile.refresh_from_db()
        self.assertFalse(self.user.profile.full_name)

    def test_profile_is_scoped_to_current_user_and_recovers_missing_profile(self):
        other = User.objects.create_user('other', 'other@ui.ac.id', PASSWORD)
        self.user.profile.delete()
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get(self.profile_url).status_code, 200)
        self.client.patch(self.profile_url, {'full_name': 'Kesya Clara'}, format='json')
        other.profile.refresh_from_db()
        self.assertEqual(other.profile.full_name, '')

    def test_photo_upload_and_validation(self):
        self.client.force_authenticate(self.user)
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            buffer = BytesIO()
            Image.new('RGB', (10, 10)).save(buffer, format='PNG')
            photo = SimpleUploadedFile('profile.png', buffer.getvalue(), content_type='image/png')
            response = self.client.patch(self.profile_url, {'photo': photo}, format='multipart')
            self.assertEqual(response.status_code, 200)
            self.assertIn('/media/profile_photos/', response.data['profile']['photo'])
            invalid = SimpleUploadedFile('fake.png', b'not an image', content_type='image/png')
            self.assertEqual(self.client.patch(self.profile_url, {'photo': invalid}, format='multipart').status_code, 400)
            for image_format in ('BMP', 'PNG'):
                buffer = BytesIO()
                Image.new('RGB', (10, 10)).save(buffer, format=image_format)
                content = buffer.getvalue()
                if image_format == 'PNG':
                    content += b'0' * (2 * 1024 * 1024)
                photo = SimpleUploadedFile('profile.img', content)
                self.assertEqual(self.client.patch(self.profile_url, {'photo': photo}, format='multipart').status_code, 400)

    def test_malformed_payload_and_method_restrictions(self):
        self.assertEqual(self.client.post(self.login_url, '{bad', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post(self.register_url, [], format='json').status_code, 400)
        for url in (self.login_url, self.register_url):
            self.assertEqual(self.client.get(url).status_code, 405)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get(self.logout_url).status_code, 405)
        self.assertEqual(self.client.post(self.profile_url).status_code, 405)

    def test_real_session_requires_csrf_for_login_profile_and_logout(self):
        client = APIClient(enforce_csrf_checks=True)
        credentials = {'username': self.user.username, 'password': PASSWORD}
        self.assertEqual(client.post(self.login_url, credentials).status_code, 403)
        self.assertEqual(client.post(self.register_url, self.registration).status_code, 403)
        token = client.get(reverse('authentication_api:api_csrf')).data['csrfToken']
        response = client.post(self.login_url, credentials, format='json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        token = response.data['csrfToken']
        self.assertEqual(client.patch(self.profile_url, self.profile_data, format='json').status_code, 403)
        self.assertEqual(client.patch(self.profile_url, self.profile_data, format='json', HTTP_X_CSRFTOKEN=token).status_code, 200)
        self.assertEqual(client.post(self.logout_url).status_code, 403)
        self.assertEqual(client.post(self.logout_url, HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_mobile_client_flow_from_android_emulator(self):
        # Meniru BakaraRequest di bakara_mobile: body form-encoded, cookie sesi,
        # header X-CSRFToken, dan Origin = base URL emulator (10.0.2.2).
        client = APIClient(enforce_csrf_checks=True)
        mobile = {'HTTP_HOST': '10.0.2.2:8000', 'HTTP_ORIGIN': 'http://10.0.2.2:8000'}
        token = client.get(reverse('authentication_api:api_csrf'), **mobile).data['csrfToken']
        credentials = {'username': self.user.username, 'password': PASSWORD}
        response = client.post(self.login_url, credentials, HTTP_X_CSRFTOKEN=token, **mobile)
        self.assertEqual(response.status_code, 200)
        token = response.data['csrfToken']
        self.assertEqual(client.get(self.profile_url, **mobile).status_code, 200)
        self.assertEqual(client.post(self.logout_url, HTTP_X_CSRFTOKEN=token, **mobile).status_code, 200)

    def test_cors_preflight_allows_flutter_web_with_credentials(self):
        response = self.client.options(
            self.login_url, HTTP_ORIGIN='http://localhost:5050',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='x-csrftoken, content-type',
        )
        self.assertEqual(response['Access-Control-Allow-Origin'], 'http://localhost:5050')
        self.assertEqual(response['Access-Control-Allow-Credentials'], 'true')
        self.assertIn('x-csrftoken', response['Access-Control-Allow-Headers'])


@patch('authentication.views.CASClient')
class MobileSsoAPITests(APITestCase):
    verifier = 'v' * 43
    challenge = None  # diisi di setUp
    app_redirect = 'bakara://sso'

    def setUp(self):
        from authentication.api_views import _pkce_challenge
        self.challenge = _pkce_challenge(self.verifier)
        self.login_url = reverse('authentication_api:api_sso_login')
        self.exchange_url = reverse('authentication_api:api_sso_exchange')
        self.profile_url = reverse('authentication_api:api_profile')

    def _start(self, cas_client, ticket=None, redirect_uri=None, challenge=None):
        params = {'redirect_uri': redirect_uri or self.app_redirect,
                  'code_challenge': challenge or self.challenge}
        if ticket:
            params['ticket'] = ticket
        return self.client.get(self.login_url, params)

    def _code_from(self, response):
        self.assertEqual(response.status_code, 302)
        query = parse_qs(urlsplit(response['Location']).query)
        return query.get('code', [None])[0], query

    def test_menolak_redirect_dan_challenge_tidak_valid(self, cas_client):
        for redirect_uri, challenge in (
            ('https://jahat.example/auth.html', self.challenge),
            ('javascript:alert(1)', self.challenge),
            ('http://localhost:5050/lain.html', self.challenge),
            (self.app_redirect, 'pendek'),
        ):
            with self.subTest(redirect_uri=redirect_uri):
                response = self.client.get(self.login_url, {
                    'redirect_uri': redirect_uri, 'code_challenge': challenge})
                self.assertEqual(response.status_code, 400)
        cas_client.assert_not_called()

    def test_tanpa_ticket_diarahkan_ke_sso_ui_dengan_service_berisi_parameter(self, cas_client):
        cas_client.return_value.get_login_url.return_value = 'https://sso.ui.ac.id/cas2/login?service=x'
        response = self._start(cas_client)
        self.assertRedirects(response, 'https://sso.ui.ac.id/cas2/login?service=x',
                             fetch_redirect_response=False)
        service_url = cas_client.call_args.kwargs['service_url']
        self.assertIn('redirect_uri=bakara%3A%2F%2Fsso', service_url)
        self.assertIn(f'code_challenge={self.challenge}', service_url)

    def test_alur_lengkap_kode_sekali_pakai_dan_pkce(self, cas_client):
        cas_client.return_value.verify_ticket.return_value = (
            'budi', {'nama': 'Budi Santoso', 'npm': '2306123456'}, None)
        code, _ = self._code_from(self._start(cas_client, ticket='ST-1'))
        self.assertTrue(code)
        # Belum ada sesi di browser: login baru terjadi saat kode ditukar.
        self.assertNotIn('_auth_user_id', self.client.session)

        client = APIClient(enforce_csrf_checks=True)
        token = client.get(reverse('authentication_api:api_csrf')).data['csrfToken']
        wrong = client.post(self.exchange_url, {'code': code, 'code_verifier': 'x' * 43},
                            HTTP_X_CSRFTOKEN=token)
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(wrong.data['message'], 'Login SSO UI gagal. Silakan coba lagi.')

        response = client.post(self.exchange_url, {'code': code, 'code_verifier': self.verifier},
                               HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user']['username'], 'budi')
        self.assertEqual(response.data['profile']['full_name'], 'Budi Santoso')
        self.assertEqual(response.data['profile']['angkatan'], 2023)
        self.assertEqual(response.data['level'], 'warning')
        self.assertIn('WhatsApp', response.data['message'])
        self.assertEqual(client.get(self.profile_url).status_code, 200)

        reuse = APIClient().post(self.exchange_url, {'code': code, 'code_verifier': self.verifier})
        self.assertEqual(reuse.status_code, 400)

    def test_user_dengan_whatsapp_mendapat_pesan_sukses(self, cas_client):
        user = User.objects.create_user('budi', 'budi@ui.ac.id', PASSWORD)
        Profile.objects.filter(user=user).update(whatsapp='081234567890')
        cas_client.return_value.verify_ticket.return_value = ('budi', {}, None)
        code, _ = self._code_from(self._start(cas_client, ticket='ST-1'))
        response = self.client.post(self.exchange_url, {'code': code, 'code_verifier': self.verifier})
        self.assertEqual(response.data['level'], 'success')
        self.assertEqual(response.data['message'], 'Selamat datang, budi!')

    def test_ticket_tidak_valid_kembali_dengan_error(self, cas_client):
        cas_client.return_value.verify_ticket.return_value = (None, None, None)
        code, query = self._code_from(self._start(cas_client, ticket='ST-x'))
        self.assertIsNone(code)
        self.assertEqual(query['error'], ['sso_failed'])

    def test_flutter_web_callback_dan_kode_kedaluwarsa(self, cas_client):
        cas_client.return_value.verify_ticket.return_value = ('budi', {}, None)
        with patch('authentication.api_views.SSO_CODE_MAX_AGE', -1):
            response = self._start(cas_client, ticket='ST-1',
                                   redirect_uri='http://localhost:5050/auth.html')
        self.assertTrue(response['Location'].startswith('http://localhost:5050/auth.html?code='))
        code, _ = self._code_from(response)
        expired = self.client.post(self.exchange_url, {'code': code, 'code_verifier': self.verifier})
        self.assertEqual(expired.status_code, 400)
        for bad in ('', 'bukan-kode', code + 'x'):
            self.assertEqual(self.client.post(self.exchange_url, {
                'code': bad, 'code_verifier': self.verifier}).status_code, 400)

    def test_pesan_login_sama_dengan_web(self, cas_client):
        User.objects.create_user('kesya_ui', 'kesya@ui.ac.id', PASSWORD)
        url = reverse('authentication_api:api_login')
        bad = self.client.post(url, {'username': 'kesya_ui', 'password': 'salah'})
        self.assertEqual(bad.data['message'], 'Please enter a correct username and password. '
                                              'Note that both fields may be case-sensitive.')
        ok = self.client.post(url, {'username': 'kesya@ui.ac.id', 'password': PASSWORD})
        self.assertEqual(ok.data['message'], 'Selamat datang kembali, kesya_ui!')

    def test_sso_token_untuk_mobile_tanpa_sesi_dan_csrf(self, cas_client):
        cas_client.return_value.verify_ticket.return_value = ('budi', {'npm': '2306123456'}, None)
        code, _ = self._code_from(self._start(cas_client, ticket='ST-1'))
        client = APIClient(enforce_csrf_checks=True)
        url = reverse('authentication_api:api_sso_token')
        self.assertEqual(client.post(url, {'code': code, 'code_verifier': 'x' * 43}).status_code, 400)
        response = client.post(url, {'code': code, 'code_verifier': self.verifier}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['level'], 'warning')
        self.assertNotIn('csrfToken', response.data)
        self.assertNotIn('_auth_user_id', client.session)
        client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(client.get(self.profile_url).data['profile']['angkatan'], 2023)
        # Kode sekali pakai.
        self.assertEqual(APIClient().post(url, {'code': code, 'code_verifier': self.verifier}).status_code, 400)


class MobileTokenAPITests(APITestCase):
    """Alur mobile ala Tutorial 10: token, tanpa cookie dan tanpa CSRF."""

    def setUp(self):
        self.user = User.objects.create_user('kesya_ui', 'kesya@ui.ac.id', PASSWORD)
        self.client = APIClient(enforce_csrf_checks=True)
        self.token_url = reverse('authentication_api:api_token_login')
        self.profile_url = reverse('authentication_api:api_profile')
        self.logout_url = reverse('authentication_api:api_logout')

    def test_login_token_profil_dan_logout(self):
        bad = self.client.post(self.token_url, {'username': 'kesya_ui', 'password': 'salah'}, format='json')
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(bad.data['message'], 'Please enter a correct username and password. '
                                              'Note that both fields may be case-sensitive.')

        response = self.client.post(self.token_url, {'username': 'kesya@ui.ac.id', 'password': PASSWORD},
                                    format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['message'], 'Selamat datang kembali, kesya_ui!')
        self.assertEqual(response.data['profile']['username'], 'kesya_ui')
        self.assertNotIn('_auth_user_id', self.client.session)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.last_login)

        self.assertEqual(self.client.get(self.profile_url).status_code, 403)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(self.client.get(self.profile_url).status_code, 200)
        self.assertEqual(self.client.patch(self.profile_url, {'line_id': 'kesya'}, format='json').status_code, 200)
        self.assertEqual(self.client.get('/api/v1/transaksi/').status_code, 200)
        self.assertEqual(self.client.post(self.logout_url).status_code, 200)
        self.assertEqual(self.client.get(self.profile_url).status_code, 403)

    def test_register_mobile_tanpa_csrf(self):
        response = self.client.post(reverse('authentication_api:api_token_register'), {
            'username': 'mahasiswa_baru', 'email': 'baru@ui.ac.id',
            'password1': PASSWORD, 'password2': PASSWORD,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        bad = self.client.post(reverse('authentication_api:api_token_register'), {
            'username': 'x', 'email': 'x@gmail.com', 'password1': PASSWORD, 'password2': PASSWORD,
        }, format='json')
        self.assertEqual(bad.status_code, 400)
        self.assertIn('email', bad.data['errors'])

    def test_cors_mengizinkan_header_authorization(self):
        response = self.client.options(
            self.profile_url, HTTP_ORIGIN='http://localhost:5050',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='GET',
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='authorization',
        )
        self.assertIn('authorization', response['Access-Control-Allow-Headers'])


class AuthSecurityTests(APITestCase):
    """Celah yang pernah ditemukan; jangan sampai terbuka lagi."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user('kesya_ui', 'kesya@ui.ac.id', PASSWORD)
        self.token_url = reverse('authentication_api:api_token_login')
        self.sso_token_url = reverse('authentication_api:api_sso_token')
        self.profile_url = reverse('authentication_api:api_profile')

    def test_kode_sso_tidak_bisa_dipalsukan_dengan_secret_key(self):
        from authentication.api_views import _pkce_challenge
        verifier = 'v' * 43
        forged = signing.dumps({'uid': str(self.user.pk), 'll': '', 'cc': _pkce_challenge(verifier)},
                               salt='authentication.sso.mobile', compress=True)
        # Kunci sesi web biasa juga bukan kode SSO.
        self.client.force_login(self.user)
        session_key = self.client.session.session_key
        for code in (forged, session_key):
            response = APIClient().post(self.sso_token_url, {'code': code, 'code_verifier': verifier})
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get(self.profile_url).status_code, 200)

    def test_body_sso_bukan_objek_tidak_membuat_server_error(self):
        self.assertEqual(self.client.post(self.sso_token_url, [], format='json').status_code, 400)

    def test_tebak_password_dibatasi_walau_ip_dipalsukan(self):
        for i in range(login_guard.MAX_FAILURES):
            # Username dan email menuju akun yang sama, jadi jatahnya digabung.
            identifier = 'kesya_ui' if i % 2 else 'KESYA@ui.ac.id'
            response = self.client.post(self.token_url, {'username': identifier, 'password': 'salah'},
                                        HTTP_X_FORWARDED_FOR=f'10.0.0.{i}')
            self.assertEqual(response.status_code, 401)
        credentials = {'username': 'kesya_ui', 'password': PASSWORD}
        blocked = self.client.post(self.token_url, credentials, HTTP_X_FORWARDED_FOR='10.9.9.9')
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.data['message'], login_guard.BLOCKED_MESSAGE)
        # Form login web memakai hitungan yang sama.
        web = self.client.post(reverse('authentication:login'), credentials)
        self.assertContains(web, login_guard.BLOCKED_MESSAGE)
        login_guard.reset('kesya_ui')
        self.assertEqual(self.client.post(self.token_url, credentials).status_code, 200)

    def test_username_tidak_boleh_email_orang_lain(self):
        url = reverse('authentication_api:api_token_register')
        data = {'email': 'baru@ui.ac.id', 'password1': PASSWORD, 'password2': PASSWORD}
        bad = self.client.post(url, data | {'username': 'rektor@ui.ac.id'}, format='json')
        self.assertEqual(bad.status_code, 400)
        self.assertIn('username', bad.data['errors'])
        self.assertEqual(self.client.post(url, data | {'username': 'baru@ui.ac.id'}, format='json').status_code, 201)

    def test_whatsapp_hanya_angka_latin(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.patch(
            self.profile_url, {'whatsapp': '08\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668'}, format='json',
        ).status_code, 400)
        self.assertEqual(self.client.patch(
            self.profile_url, {'whatsapp': '0812\u0663\u0664\u0665\u0666\u0667\u0668'}, format='json',
        ).status_code, 400)

    def _token_client(self):
        token = self.client.post(self.token_url, {'username': 'kesya_ui', 'password': PASSWORD}).data['token']
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        return client

    def test_nonaktifkan_akun(self):
        seller = User.objects.create_user('penjual', 'penjual@ui.ac.id', PASSWORD)
        item = self._barang(seller)
        Barang.objects.filter(pk=item.pk).update(status=Barang.DALAM_PROSES)
        MinatBarang.objects.create(barang=item, pembeli=self.user)
        client = self._token_client()
        self.assertEqual(client.delete(self.profile_url).status_code, 400)
        self.assertEqual(client.delete(self.profile_url, [], format='json').status_code, 400)
        response = client.delete(self.profile_url, {'confirm': 'kesya_ui'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertFalse(MinatBarang.objects.filter(pembeli=self.user).exists())
        self.assertEqual(client.get(self.profile_url).status_code, 403)
        self.assertEqual(self.client.post(
            self.token_url, {'username': 'kesya_ui', 'password': PASSWORD}).status_code, 401)

    def test_login_akun_nonaktif_diberi_tahu_hanya_jika_password_benar(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        for identifier in ('kesya_ui', 'kesya@ui.ac.id'):
            right = {'username': identifier, 'password': PASSWORD}
            wrong = right | {'password': 'salah'}
            text = 'Akun ini sudah dinonaktifkan.'
            self.assertEqual(self.client.post(self.token_url, right).data['message'], text)
            self.assertNotEqual(self.client.post(self.token_url, wrong).data['message'], text)
            self.assertContains(self.client.post(reverse('authentication:login'), right), text)
            self.assertNotContains(self.client.post(reverse('authentication:login'), wrong), text)

    def test_temuan_audit_username_dan_spasi(self):
        # Username beda huruf besar/kecil ditolak di web, spasi login diabaikan.
        self.client.post(reverse('authentication:register'), {
            'username': 'KESYA_UI', 'email': 'lain@ui.ac.id', 'password1': PASSWORD, 'password2': PASSWORD})
        self.assertFalse(User.objects.filter(email='lain@ui.ac.id').exists())
        padded = {'username': '  kesya@ui.ac.id ', 'password': PASSWORD}
        self.assertEqual(self.client.post(self.token_url, padded).status_code, 200)
        self.assertEqual(self.client.post(reverse('authentication:login'), padded).status_code, 302)

    def test_whatsapp_tanpa_angka_tidak_membuat_link(self):
        self.assertEqual(Profile(whatsapp='-').whatsapp_link, '')

    def test_nonaktifkan_akun_dari_web_mengeluarkan_mobile(self):
        mobile = self._token_client()
        url = reverse('authentication:deactivate')
        self.assertEqual(self.client.get(url).status_code, 302)  # wajib login
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse('main:show_profil')), url)
        self.assertContains(self.client.get(url), 'kesya_ui')
        self.assertContains(self.client.post(url, {'confirm': 'salah'}), 'Ketik username kamu untuk konfirmasi.')
        own = self._barang(self.user)
        self.assertContains(self.client.post(url, {'confirm': 'kesya_ui'}), 'Hapus dulu barang kamu')
        own.delete()
        self.assertEqual(mobile.get(self.profile_url).status_code, 200)
        response = self.client.post(url, {'confirm': 'kesya_ui'}, follow=True)
        self.assertContains(response, 'Akun kamu sudah dinonaktifkan.')
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(mobile.get(self.profile_url).status_code, 403)

    def test_nonaktifkan_ditolak_saat_masih_ada_barang_atau_transaksi(self):
        seller = User.objects.create_user('penjual', 'penjual@ui.ac.id', PASSWORD)
        client = self._token_client()
        own = self._barang(self.user)
        confirm = {'confirm': 'kesya_ui'}
        self.assertEqual(client.delete(self.profile_url, confirm, format='json').status_code, 409)
        own.delete()
        Transaksi.objects.create(barang=self._barang(seller), pembeli=self.user)
        self.assertEqual(client.delete(self.profile_url, confirm, format='json').status_code, 409)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def _barang(self, owner):
        return Barang.objects.create(penjual=owner, nama='Lampu', deskripsi='Lampu belajar',
                                     harga=10000, lokasi='Depok')

    @patch('authentication.views.CASClient')
    def test_sso_web_menolak_akun_nonaktif(self, cas_client):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        cas_client.return_value.verify_ticket.return_value = ('kesya', {}, None)
        response = self.client.get(reverse('authentication:login_sso'), {'ticket': 'ST-1'}, follow=True)
        self.assertContains(response, 'Akun ini sudah dinonaktifkan.')
        self.assertNotIn('_auth_user_id', self.client.session)
