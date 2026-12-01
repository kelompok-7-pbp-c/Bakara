import base64
import hashlib
import secrets

from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.middleware.csrf import get_token
from django.shortcuts import redirect
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.decorators import (
    api_view, authentication_classes, parser_classes, permission_classes,
)
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import Profile, User
from .serializers import (
    LoginSerializer, ProfileSerializer, RegisterSerializer, UserSummarySerializer,
)
from .views import (
    _build_sso_client, _get_or_create_sso_user, _prefill_profile_from_sso,
)


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def api_csrf(request):
    return Response({'csrfToken': get_token(request)})


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([JSONParser, FormParser, MultiPartParser])
def api_register(request):
    serializer = RegisterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({'status': False, 'message': 'Data registrasi tidak valid.',
                         'errors': serializer.errors}, status=400)
    user = serializer.save()
    return Response({'status': True, 'message': 'Registrasi berhasil.',
                     'user': UserSummarySerializer(user).data}, status=201)


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([JSONParser, FormParser, MultiPartParser])
def api_login(request):
    serializer = LoginSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({'status': False, 'message': 'Data login tidak valid.',
                         'errors': serializer.errors}, status=400)
    identifier = serializer.validated_data['identifier']
    username = identifier
    if '@' in identifier:
        user = User.objects.filter(email__iexact=identifier).first()
        if user:
            username = user.username
    user = authenticate(request, username=username, password=serializer.validated_data['password'])
    if user is None:
        return Response({'status': False, 'message': 'Kredensial tidak valid.'}, status=401)
    
    login(request, user)
    token, _ = Token.objects.get_or_create(user=user)
    profile, _ = Profile.objects.get_or_create(user=user)
    
    return Response({
        'status': True,
        'message': 'Login berhasil.',
        'token': token.key,
        'user': UserSummarySerializer(user).data,
        'profile': ProfileSerializer(profile, context={'request': request}).data,
        'csrfToken': get_token(request),
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def api_logout(request):
    username = request.user.username
    if request.auth and hasattr(request.auth, 'delete'):
        request.auth.delete()
    logout(request)
    return Response({'status': True, 'message': f'Logout berhasil untuk {username}.'})


@api_view(['GET', 'PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, FormParser, MultiPartParser])
def api_profile(request):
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


# ==========================================
# ENDPOINT SSO UI UNTUK MOBILE (PKCE FLOW)
# ==========================================

@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def api_sso_login(request):
    """
    Tahap 1 SSO Mobile:
    Menerima redirect_uri & code_challenge dari Flutter,
    lalu mengarahkan peramban ke halaman login CAS UI (SSO).
    Saat CAS redirect balik dengan ?ticket=..., tiket diverifikasi
    lalu user di-redirect kembali ke Flutter beserta authorization code.
    """
    ticket = request.GET.get('ticket')
    client = _build_sso_client(request)

    # 1. Permintaan awal dari Flutter: simpan parameter PKCE lalu arahkan ke SSO UI
    if not ticket:
        redirect_uri = request.GET.get('redirect_uri', 'bakara://sso')
        code_challenge = request.GET.get('code_challenge', '')
        request.session['sso_redirect_uri'] = redirect_uri
        request.session['sso_code_challenge'] = code_challenge
        return redirect(client.get_login_url())

    # 2. Callback dari SSO UI: verifikasi tiket CAS
    redirect_uri = request.session.pop('sso_redirect_uri', 'bakara://sso')
    code_challenge = request.session.pop('sso_code_challenge', '')

    try:
        sso_username, attributes, _ = client.verify_ticket(ticket)
    except Exception:
        sso_username = None

    delimiter = '&' if '?' in redirect_uri else '?'
    if not sso_username:
        return redirect(f"{redirect_uri}{delimiter}error=sso_failed")

    # Ambil atau buat akun user dari SSO
    user = _get_or_create_sso_user(sso_username)
    _prefill_profile_from_sso(user, attributes or {})

    # Buat kode sekali pakai (berlaku 5 menit) untuk ditukar dengan token
    auth_code = secrets.token_urlsafe(32)
    cache.set(f'sso_pkce_{auth_code}', {
        'user_id': str(user.pk),
        'code_challenge': code_challenge,
    }, timeout=300)

    # Redirect kembali ke Flutter (lewat custom scheme bakara:// atau auth.html)
    return redirect(f"{redirect_uri}{delimiter}code={auth_code}")


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([JSONParser, FormParser])
def api_sso_token(request):
    """
    Tahap 2 SSO Mobile:
    Flutter menukar `code` dan `code_verifier` dengan token login DRF.
    """
    code = request.data.get('code')
    verifier = request.data.get('code_verifier')

    if not code or not verifier:
        return Response({'status': False, 'message': 'Kode atau verifier tidak disertakan.'}, status=400)

    cached_data = cache.get(f'sso_pkce_{code}')
    if not cached_data:
        return Response({'status': False, 'message': 'Kode kedaluwarsa atau tidak valid.'}, status=400)
    cache.delete(f'sso_pkce_{code}')

    # Verifikasi PKCE: hash(code_verifier) harus sama dengan code_challenge
    computed_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode('ascii')).digest()
    ).decode('ascii').rstrip('=')

    if computed_challenge != cached_data.get('code_challenge'):
        return Response({'status': False, 'message': 'Validasi PKCE gagal.'}, status=400)

    user = User.objects.get(pk=cached_data['user_id'])
    login(request, user)
    token, _ = Token.objects.get_or_create(user=user)
    profile, _ = Profile.objects.get_or_create(user=user)

    return Response({
        'status': True,
        'message': f'Selamat datang, {user.username}!',
        'token': token.key,
        'user': UserSummarySerializer(user).data,
        'profile': ProfileSerializer(profile, context={'request': request}).data,
    })