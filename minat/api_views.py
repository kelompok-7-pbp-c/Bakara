import uuid

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from katalog.models import Barang
from transaksi.models import Transaksi
from .models import MinatBarang
from .queries import (
    PESAN_BATAL_DITOLAK,
    daftar_minat_aktif,
    pesan_transaksi_aktif_barang,
    transaksi_aktif_pembeli,
)
from . import layanan
from .permissions import IsAuthenticatedMinatParticipant
from .serializers import MinatBarangSerializer


@api_view(['GET', 'HEAD', 'POST'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsAuthenticatedMinatParticipant])
def minat_list(request):
    if request.method in ('GET', 'HEAD'):
        queryset = daftar_minat_aktif().filter(
            Q(barang__penjual=request.user) | Q(pembeli=request.user)
        ).select_related('barang', 'barang__penjual__profile', 'pembeli__profile')
        peran = request.query_params.get('peran', '').strip()
        if peran == 'pembeli':
            queryset = queryset.filter(pembeli=request.user)
        elif peran == 'penjual':
            queryset = queryset.filter(barang__penjual=request.user)
        elif peran:
            raise ValidationError({'peran': ['Pilih pembeli atau penjual.']})
        serializer = MinatBarangSerializer(queryset.order_by('-dibuat_pada'), many=True, context={'request': request})
        # len(data) memakai hasil yang sudah diambil, tanpa query COUNT kedua.
        data = serializer.data
        return Response({'minat': data, 'total': len(data)})

    barang_id = request.data.get('barang')
    try:
        # ID kosong atau bukan UUID dijawab 400, bukan 500 dari get_object_or_404.
        barang_uuid = uuid.UUID(str(barang_id or ''))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError({'barang': ['ID barang tidak valid.']})
    barang = get_object_or_404(Barang, pk=barang_uuid)

    # Pengecekan dan penguncian sama dengan halaman web (minat/layanan.py).
    hasil = layanan.tandai_minat(barang, request.user)
    if hasil.hasil == layanan.BARANG_SENDIRI:
        raise PermissionDenied(hasil.pesan)
    if hasil.hasil in (layanan.TIDAK_TERSEDIA, layanan.KUOTA_PENUH):
        raise ValidationError({'barang': [hasil.pesan]})
    kode = (status.HTTP_201_CREATED if hasil.hasil == layanan.DIBUAT
            else status.HTTP_200_OK)
    return Response(
        MinatBarangSerializer(hasil.minat, context={'request': request}).data,
        status=kode,
    )


@api_view(['GET', 'HEAD', 'DELETE'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsAuthenticatedMinatParticipant])
def minat_detail(request, minat_id):
    minat = get_object_or_404(MinatBarang.objects.select_related('barang__penjual__profile', 'pembeli__profile'), pk=minat_id)
    permission = IsAuthenticatedMinatParticipant()
    if not permission.has_object_permission(request, None, minat):
        raise PermissionDenied(permission.message)
    if request.method in ('GET', 'HEAD'):
        return Response(MinatBarangSerializer(minat, context={'request': request}).data)
    if minat.pembeli_id != request.user.id:
        raise PermissionDenied('Hanya pembeli yang dapat membatalkan minat ini.')
    if transaksi_aktif_pembeli(minat.barang, request.user):
        return Response({'detail': PESAN_BATAL_DITOLAK}, status=status.HTTP_409_CONFLICT)
    minat.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['POST'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsAuthenticatedMinatParticipant])
def minat_proses_transaksi(request, minat_id):
    with transaction.atomic():
        minat = get_object_or_404(MinatBarang.objects.select_related('barang', 'pembeli'), pk=minat_id)
        if minat.barang.penjual_id != request.user.id:
            raise PermissionDenied('Hanya penjual barang yang dapat memproses minat ini.')
        barang = Barang.objects.select_for_update().get(pk=minat.barang_id)
        if barang.status != Barang.TERSEDIA:
            return Response({'detail': 'Barang ini sudah diproses atau tidak tersedia.'}, status=status.HTTP_409_CONFLICT)
        pesan = pesan_transaksi_aktif_barang(barang, minat.pembeli)
        if pesan:
            return Response({'detail': pesan}, status=status.HTTP_409_CONFLICT)
        transaksi = Transaksi.objects.create(barang=barang, pembeli=minat.pembeli, status=Transaksi.DISETUJUI)
        barang.status = Barang.DALAM_PROSES
        barang.save(update_fields=['status', 'diperbarui_pada'])
    return Response({'transaksi': str(transaksi.pk), 'status': transaksi.status}, status=status.HTTP_201_CREATED)
