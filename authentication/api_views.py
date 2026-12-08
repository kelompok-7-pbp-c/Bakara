import base64
import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from xml.etree.ElementTree import ParseError

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.signals import user_logged_in
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.sessions.backends.db import SessionStore
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.middleware.csrf import get_token
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import (
    api_view, authentication_classes, parser_classes, permission_classes,
)
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.authtoken.models import Token
from rest_framework.response import Response

from katalog.models import Barang
from minat.models import MinatBarang
from transaksi.models import Transaksi

from . import login_guard
from .models import Profile, User
from .serializers import LoginSerializer, ProfileSerializer, RegisterSerializer, UserSummarySerializer
from .views import _build_sso_client, _get_or_create_sso_user, _prefill_profile_from_sso, sso_welcome_message


def _login_payload(request, user, message, level='success', token=None):
    profile, _ = Profile.objects.get_or_create(user=user)
    payload = {
        'status': True, 'message': message, 'level': level,
        'user': UserSummarySerializer(user).data,
        'profile': ProfileSerializer(profile, context={'request': request}).data,
    }
    if token is None:
        payload['csrfToken'] = get_token(request)
    else:
        payload['token'] = token.key
    return payload


def _issue_token(user):
    """Token DRF untuk aplikasi mobile; last_login ikut diperbarui seperti login biasa."""
    user_logged_in.send(sender=user.__class__, request=None, user=user)
    token, _ = Token.objects.get_or_create(user=user)
    return token


def _register(request):
    serializer = RegisterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({'status': False, 'message': 'Data registrasi tidak valid.',
                         'errors': serializer.errors}, status=400)
    user = serializer.save()
    return Response({'status': True, 'message': 'Registrasi berhasil.',
                     'user': UserSummarySerializer(user).data}, status=201)


def _authenticate_credentials(request):
    """Kembalikan (user, None) atau (None, respons error) dengan pesan yang sama seperti web."""
    serializer = LoginSerializer(data=request.data)
    if not serializer.is_valid():
        return None, Response({'status': False, 'message': 'Data login tidak valid.',
                               'errors': serializer.errors}, status=400)
    identifier = serializer.validated_data['identifier']
    username = identifier
    if '@' in identifier:
        user = User.objects.filter(email__iexact=identifier).first()
        if user:
            username = user.username
    if login_guard.is_blocked(username):
        return None, Response({'status': False, 'message': login_guard.BLOCKED_MESSAGE}, status=429)
    user = authenticate(request, username=username, password=serializer.validated_data['password'])
    if user is None:
        login_guard.record_failure(username)
        # Pesan sama dengan form login web (AuthenticationForm).
        message = AuthenticationForm.error_messages['invalid_login'] % {
            'username': User._meta.get_field(User.USERNAME_FIELD).verbose_name,
        }
        return None, Response({'status': False, 'message': message}, status=401)
    login_guard.reset(username)
    return user, None


def _deactivate(request):
    """Nonaktifkan akun sendiri (soft delete): riwayat transaksi & ulasan tetap ada."""
    data = request.data if hasattr(request.data, 'get') else {}
    if data.get('confirm') != request.user.username:
        return Response({'status': False, 'message': 'Ketik username kamu untuk konfirmasi.'}, status=400)
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=request.user.pk)
        if Transaksi.objects.filter(
            Q(pembeli=user) | Q(barang__penjual=user),
            status__in=[Transaksi.MENUNGGU, Transaksi.DISETUJUI],
        ).exists():
            return Response({'status': False, 'message':
                             'Selesaikan atau batalkan transaksi yang masih berjalan dulu.'}, status=409)
        if Barang.objects.filter(penjual=user).exclude(status=Barang.SELESAI).exists():
            return Response({'status': False, 'message':
                             'Hapus dulu barang kamu yang masih tampil di katalog.'}, status=409)
        # Kontaknya tidak perlu lagi terlihat oleh pemilik barang yang diminati.
        MinatBarang.objects.filter(pembeli=user, barang__status=Barang.TERSEDIA).delete()
        Token.objects.filter(user=user).delete()
        user.is_active = False
        user.save(update_fields=['is_active'])
    logout(request)
    return Response({'status': True, 'message': 'Akun kamu sudah dinonaktifkan.'})


def _welcome_back(user):
    return f'Selamat datang kembali, {user.username}!'


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def api_csrf(request):
    return Response({'csrfToken': get_token(request)})


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([JSONParser, FormParser, MultiPartParser])
@csrf_protect
def api_register(request):
    return _register(request)


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([JSONParser, FormParser, MultiPartParser])
@csrf_protect
def api_login(request):
    user, error = _authenticate_credentials(request)
    if error:
        return error
    login(request, user)
    return Response(_login_payload(request, user, _welcome_back(user)))


# ---------------------------------------------------------------------------
# Autentikasi token untuk aplikasi mobile (Tutorial 10).
# Tanpa cookie dan tanpa CSRF: request berikutnya cukup membawa header
# `Authorization: Token <token>`.
# ---------------------------------------------------------------------------
@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([JSONParser, FormParser, MultiPartParser])
def api_token_login(request):
    user, error = _authenticate_credentials(request)
    if error:
        return error
    return Response(_login_payload(request, user, _welcome_back(user), token=_issue_token(user)))


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([JSONParser, FormParser, MultiPartParser])
def api_token_register(request):
    return _register(request)


@api_view(['POST'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsAuthenticated])
def api_logout(request):
    username = request.user.username
    if isinstance(request.auth, Token):
        request.auth.delete()  # logout mobile: token dicabut
    else:
        logout(request)
    return Response({'status': True, 'message': f'Logout berhasil untuk {username}.'})


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, FormParser, MultiPartParser])
def api_profile(request):
    if request.method == 'DELETE':
        return _deactivate(request)
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == 'GET':
        return Response({'status': True, 'profile': ProfileSerializer(
            profile, context={'request': request},
        ).data})
    serializer = ProfileSerializer(
        profile, data=request.data, partial=request.method == 'PATCH', context={'request': request},
    )
    if not serializer.is_valid():
        return Response({'status': False, 'message': 'Data profil tidak valid.',
                         'errors': serializer.errors}, status=400)
    serializer.save()
    return Response({'status': True, 'message': 'Profil berhasil diperbarui.', 'profile': serializer.data})


# ---------------------------------------------------------------------------
# SSO UI untuk aplikasi mobile
#
# 1. Aplikasi membuka GET sso/login/?redirect_uri=...&code_challenge=... di
#    browser. Server meneruskan ke SSO UI (CAS), lalu SSO UI kembali ke URL yang
#    sama membawa `ticket`.
# 2. Ticket diverifikasi dengan cara yang sama seperti login SSO web, lalu
#    browser diarahkan ke redirect_uri?code=<kode sekali pakai>.
# 3. Aplikasi menukar kode lewat POST sso/exchange/ beserta code_verifier
#    (PKCE) sehingga sesi login tersimpan di aplikasi, bukan di browser.
#
# Kode berupa kunci acak yang datanya disimpan di database (tabel sesi Django),
# bukan data bertanda tangan SECRET_KEY, jadi tidak bisa dipalsukan dari luar.
# ---------------------------------------------------------------------------
SSO_CODE_FIELD = 'sso_mobile_code'
SSO_CODE_MAX_AGE = 300  # detik
SSO_FAILED_MESSAGE = 'Login SSO UI gagal. Silakan coba lagi.'
_SSO_CODE_RE = re.compile(r'[a-z0-9]{32}')
_PKCE_CHALLENGE_RE = re.compile(r'[A-Za-z0-9_-]{43}')
_PKCE_VERIFIER_RE = re.compile(r'[A-Za-z0-9._~-]{43,128}')


class _AppRedirect(HttpResponseRedirect):
    allowed_schemes = ['http', 'https', settings.MOBILE_SSO_APP_SCHEME]


def _is_allowed_sso_redirect(uri):
    parts = urlsplit(uri)
    if parts.scheme == settings.MOBILE_SSO_APP_SCHEME:
        return True  # aplikasi Android/iOS (bakara://sso)
    # Flutter web: halaman web/auth.html pada origin yang diizinkan CORS.
    if parts.scheme not in ('http', 'https') or parts.path != '/auth.html':
        return False
    origin = f'{parts.scheme}://{parts.netloc}'
    if origin in getattr(settings, 'CORS_ALLOWED_ORIGINS', []):
        return True
    return any(re.match(pattern, origin)
               for pattern in getattr(settings, 'CORS_ALLOWED_ORIGIN_REGEXES', []))


def _with_query(uri, **params):
    parts = urlsplit(uri)
    query = parse_qsl(parts.query, keep_blank_values=True) + list(params.items())
    return urlunsplit(parts._replace(query=urlencode(query)))


def _pkce_challenge(verifier):
    digest = hashlib.sha256(verifier.encode('ascii')).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')


def _create_sso_code(user, challenge):
    store = SessionStore()
    store[SSO_CODE_FIELD] = {'uid': str(user.pk), 'cc': challenge}
    store.set_expiry(SSO_CODE_MAX_AGE)
    store.create()
    # create() membuat kunci dan menyimpan data di atas sekaligus.
    return store.session_key


@require_GET
def api_sso_login(request):
    redirect_uri = request.GET.get('redirect_uri', '')
    challenge = request.GET.get('code_challenge', '')
    if not _is_allowed_sso_redirect(redirect_uri) or not _PKCE_CHALLENGE_RE.fullmatch(challenge):
        return HttpResponseBadRequest('Permintaan login SSO tidak valid.')

    client = _build_sso_client(request, {'redirect_uri': redirect_uri, 'code_challenge': challenge})
    ticket = request.GET.get('ticket')
    if not ticket:
        return HttpResponseRedirect(client.get_login_url())

    try:
        sso_username, attributes, _ = client.verify_ticket(ticket)
    except (requests.RequestException, ParseError):
        sso_username = None
    if not sso_username:
        return _AppRedirect(_with_query(redirect_uri, error='sso_failed'))

    user = _get_or_create_sso_user(sso_username)
    if not user.is_active:
        return _AppRedirect(_with_query(redirect_uri, error='sso_failed'))
    _prefill_profile_from_sso(user, attributes or {})
    return _AppRedirect(_with_query(redirect_uri, code=_create_sso_code(user, challenge)))


def _user_from_sso_code(request):
    if not hasattr(request.data, 'get'):
        return None
    code = str(request.data.get('code', ''))
    verifier = str(request.data.get('code_verifier', ''))
    if not _SSO_CODE_RE.fullmatch(code) or not _PKCE_VERIFIER_RE.fullmatch(verifier):
        return None
    payload = SessionStore(session_key=code).get(SSO_CODE_FIELD)
    if not payload or not constant_time_compare(_pkce_challenge(verifier), payload['cc']):
        return None
    # Sekali pakai: hanya request yang berhasil menghapus baris ini yang lolos.
    deleted, _ = SessionStore.get_model_class().objects.filter(session_key=code).delete()
    if not deleted:
        return None
    return User.objects.filter(pk=payload['uid'], is_active=True).first()


def _sso_welcome(user):
    level, message = sso_welcome_message(user)
    return message, 'warning' if level == messages.WARNING else 'success'


def _sso_failed():
    return Response({'status': False, 'message': SSO_FAILED_MESSAGE}, status=400)


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([JSONParser, FormParser, MultiPartParser])
@csrf_protect
def api_sso_exchange(request):
    user = _user_from_sso_code(request)
    if user is None:
        return _sso_failed()
    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    message, level = _sso_welcome(user)
    return Response(_login_payload(request, user, message, level))


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([JSONParser, FormParser, MultiPartParser])
def api_sso_token(request):
    """Sama seperti sso/exchange/, tetapi mengembalikan token (tanpa sesi/CSRF)."""
    user = _user_from_sso_code(request)
    if user is None:
        return _sso_failed()
    message, level = _sso_welcome(user)
    return Response(_login_payload(request, user, message, level, token=_issue_token(user)))
