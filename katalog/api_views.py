import uuid

from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from katalog.models import Barang
from katalog.permissions import IsPenjualOrReadOnly
from katalog.serializers import BarangSerializer
from minat.models import MinatBarang
from transaksi.models import Transaksi

MANUAL_STATUS_CHOICES = (Barang.TERSEDIA, Barang.SELESAI)


@api_view(['GET', 'HEAD', 'POST'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsPenjualOrReadOnly])
def barang_list(request):
    if request.method in ('GET', 'HEAD'):
        queryset = Barang.objects.select_related('penjual').all()

        # Batas visibilitas: tidak bisa dilewati lewat ?status= atau ?penjual=
        if not request.user.is_authenticated:
            queryset = queryset.filter(status=Barang.TERSEDIA)
        elif not (request.user.is_staff or request.user.is_superuser):
            queryset = queryset.filter(
                Q(status=Barang.TERSEDIA) | Q(penjual=request.user)
            )

        kategori = request.query_params.get('kategori', '').strip()
        jenis = request.query_params.get('jenis', '').strip()
        search_query = request.query_params.get('search', '').strip()
        sort = request.query_params.get('sort', '').strip()
        status_barang = request.query_params.get('status', '').strip()
        penjual_id = request.query_params.get('penjual', '').strip()

        if status_barang:
            queryset = queryset.filter(status=status_barang)
        if penjual_id:
            try:
                penjual_uuid = uuid.UUID(penjual_id)
            except ValueError:
                return Response(
                    {'penjual': ['ID penjual tidak valid.']},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(penjual__id=penjual_uuid)

        # Katalog umum (tanpa filter status/penjual eksplisit):
        # sembunyikan barang SELESAI dan barang DALAM_PROSES milik orang lain
        if not status_barang and not penjual_id:
            if request.user.is_authenticated:
                queryset = queryset.filter(
                    Q(status=Barang.TERSEDIA)
                    | Q(penjual=request.user, status=Barang.DALAM_PROSES)
                )
            else:
                queryset = queryset.filter(status=Barang.TERSEDIA)

        queryset = queryset.filter_katalog(
            kategori=kategori or None,
            jenis=jenis or None,
            search_query=search_query or None,
            sort=sort or None,
        )

        # Anotasi untuk mencegah N+1 query di BarangSerializer
        if request.user.is_authenticated:
            queryset = queryset.annotate(
                has_locked_trx=Exists(
                    Transaksi.objects.filter(
                        barang_id=OuterRef('pk'),
                        status__in=['menunggu', 'disetujui', 'selesai'],
                    )
                ),
                user_has_minat=Exists(
                    MinatBarang.objects.filter(
                        barang_id=OuterRef('pk'),
                        pembeli=request.user,
                    )
                ),
            )

        serializer = BarangSerializer(
            queryset,
            many=True,
            context={'request': request},
        )
        return Response(serializer.data)

    # Method POST: Tambah barang baru (wajib login)
    serializer = BarangSerializer(
        data=request.data,
        context={'request': request},
    )
    serializer.is_valid(raise_exception=True)
    serializer.save(penjual=request.user)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'HEAD', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsPenjualOrReadOnly])
def barang_detail(request, barang_id):
    if request.method in ('GET', 'HEAD'):
        barang = get_object_or_404(
            Barang.objects.select_related('penjual'),
            pk=barang_id,
        )
        serializer = BarangSerializer(barang, context={'request': request})
        return Response(serializer.data)

    with transaction.atomic():
        barang = get_object_or_404(
            Barang.objects.select_for_update(),
            pk=barang_id,
        )

        permission = IsPenjualOrReadOnly()
        if not permission.has_object_permission(request, None, barang):
            raise PermissionDenied(permission.message)

        if request.method == 'DELETE':
            if not barang.bisa_dimodifikasi:
                return Response(
                    {
                        'detail': 'Barang tidak dapat dihapus karena sedang dalam proses atau memiliki riwayat transaksi.'
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            barang.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        # Method PUT / PATCH
        if not barang.bisa_dimodifikasi:
            return Response(
                {
                    'detail': 'Barang tidak dapat diubah karena sedang dalam proses atau memiliki riwayat transaksi.'
                },
                status=status.HTTP_409_CONFLICT,
            )

        serializer = BarangSerializer(
            barang,
            data=request.data,
            partial=(request.method == 'PATCH'),
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


@api_view(['POST', 'PATCH'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsPenjualOrReadOnly])
def barang_status(request, barang_id):
    with transaction.atomic():
        barang = get_object_or_404(
            Barang.objects.select_for_update(),
            pk=barang_id,
        )

        permission = IsPenjualOrReadOnly()
        if not permission.has_object_permission(request, None, barang):
            raise PermissionDenied(permission.message)

        if barang.status == Barang.DALAM_PROSES or barang.punya_transaksi_terkunci():
            return Response(
                {
                    'detail': 'Status barang tidak dapat diubah manual karena sedang dalam proses atau sudah memiliki transaksi.'
                },
                status=status.HTTP_409_CONFLICT,
            )

        raw_status = request.data.get('status')
        if not isinstance(raw_status, str):
            return Response(
                {'status': ['Status harus berupa teks yang valid.']},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_status = raw_status.strip()
        if new_status not in MANUAL_STATUS_CHOICES:
            return Response(
                {
                    'status': [
                        f"Status tidak valid. Pilih salah satu dari: {', '.join(MANUAL_STATUS_CHOICES)}."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        barang.status = new_status
        barang.save(update_fields=['status', 'diperbarui_pada'])
        serializer = BarangSerializer(barang, context={'request': request})
        return Response(serializer.data)