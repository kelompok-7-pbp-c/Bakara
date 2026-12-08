from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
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
from review.models import Review
from .models import Transaksi
from .permissions import IsPembeliOrPenjual
from .serializers import TransaksiSerializer


@api_view(['GET', 'HEAD', 'POST'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsPembeliOrPenjual])
def transaksi_list(request):
    if request.method in ('GET', 'HEAD'):
        queryset = (
            Transaksi.objects
            .filter(Q(pembeli=request.user) | Q(barang__penjual=request.user))
            .select_related(
                'barang',
                'barang__penjual',
                'barang__penjual__profile',
                'pembeli',
                'pembeli__profile',
            )
            .annotate(
                has_review=Exists(
                    Review.objects.filter(transaksi_id=OuterRef('pk'))
                )
            )
            .order_by('-dibuat_pada')
        )

        status_filter = request.query_params.get('status', '').strip()
        peran = request.query_params.get('peran', '').strip()
        search_query = request.query_params.get('search', '').strip()

        if status_filter:
            status_list = [s.strip() for s in status_filter.split(',') if s.strip()]
            queryset = queryset.filter(status__in=status_list)
        if peran == 'pembeli':
            queryset = queryset.filter(pembeli=request.user)
        elif peran == 'penjual':
            queryset = queryset.filter(barang__penjual=request.user)
        if search_query:
            queryset = queryset.filter(
                Q(barang__nama__icontains=search_query)
                | Q(pembeli__username__icontains=search_query)
                | Q(pembeli__profile__full_name__icontains=search_query)
                | Q(barang__penjual__username__icontains=search_query)
                | Q(barang__penjual__profile__full_name__icontains=search_query)
            )

        serializer = TransaksiSerializer(
            queryset,
            many=True,
            context={'request': request},
        )
        data = serializer.data
        return Response({'transaksi': data, 'total': len(data)})

    with transaction.atomic():
        serializer = TransaksiSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        barang = Barang.objects.select_for_update().get(
            pk=serializer.validated_data['barang'].pk
        )
        if barang.status != Barang.TERSEDIA:
            return Response(
                {'barang': ['Barang ini sudah tidak tersedia.']},
                status=status.HTTP_409_CONFLICT,
            )
        try:
            serializer.save(pembeli=request.user, barang=barang)
        except IntegrityError:
            return Response(
                {'detail': 'Kamu sudah memiliki transaksi aktif untuk barang ini.'},
                status=status.HTTP_409_CONFLICT,
            )
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'HEAD', 'DELETE'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsPembeliOrPenjual])
def transaksi_detail(request, transaksi_id):
    if request.method in ('GET', 'HEAD'):
        transaksi = get_object_or_404(
            Transaksi.objects.select_related(
                'barang',
                'barang__penjual',
                'barang__penjual__profile',
                'pembeli',
                'pembeli__profile',
            ),
            pk=transaksi_id,
        )
        permission = IsPembeliOrPenjual()
        if not permission.has_object_permission(request, None, transaksi):
            raise PermissionDenied(permission.message)
        serializer = TransaksiSerializer(transaksi, context={'request': request})
        return Response(serializer.data)

    with transaction.atomic():
        transaksi = get_object_or_404(
            Transaksi.objects.select_for_update().select_related(
                'barang',
                'barang__penjual',
                'barang__penjual__profile',
                'pembeli',
                'pembeli__profile',
            ),
            pk=transaksi_id,
        )
        barang = Barang.objects.select_for_update().get(pk=transaksi.barang_id)
        transaksi.barang = barang

        permission = IsPembeliOrPenjual()
        if not permission.has_object_permission(request, None, transaksi):
            raise PermissionDenied(permission.message)

        if not transaksi.bisa_dibatalkan_oleh(request.user):
            return Response(
                {'detail': 'Transaksi ini tidak dapat dibatalkan.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        status_awal = transaksi.status
        transaksi.status = Transaksi.DIBATALKAN
        transaksi.save(update_fields=['status', 'diperbarui_pada'])

        if status_awal == Transaksi.DISETUJUI and barang.status != Barang.SELESAI:
            barang.status = Barang.TERSEDIA
            barang.save(update_fields=['status', 'diperbarui_pada'])

    serializer = TransaksiSerializer(transaksi, context={'request': request})
    return Response(serializer.data)


@api_view(['POST', 'PATCH'])
@authentication_classes([SessionAuthentication, TokenAuthentication])
@permission_classes([IsPembeliOrPenjual])
def transaksi_aksi(request, transaksi_id):
    raw_aksi = request.data.get('aksi', '') if hasattr(request.data, 'get') else ''
    if not isinstance(raw_aksi, str):
        return Response(
            {'aksi': ['Aksi harus berupa teks.']},
            status=status.HTTP_400_BAD_REQUEST,
        )
    aksi = raw_aksi.strip()
    user = request.user

    with transaction.atomic():
        transaksi = get_object_or_404(
            Transaksi.objects.select_for_update().select_related(
                'barang', 'barang__penjual'
            ),
            pk=transaksi_id,
        )
        barang = Barang.objects.select_for_update().get(pk=transaksi.barang_id)
        transaksi.barang = barang

        permission = IsPembeliOrPenjual()
        if not permission.has_object_permission(request, None, transaksi):
            raise PermissionDenied(permission.message)

        if aksi == 'setujui':
            if barang.penjual != user:
                raise PermissionDenied('Hanya penjual yang dapat menyetujui transaksi.')

            if not transaksi.bisa_disetujui_oleh(user):
                return Response(
                    {'detail': 'Transaksi tidak dapat disetujui pada status saat ini.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            sudah_ada_disetujui = Transaksi.objects.filter(
                barang=barang,
                status=Transaksi.DISETUJUI,
            ).exclude(pk=transaksi.pk).exists()

            if sudah_ada_disetujui or barang.status != Barang.TERSEDIA:
                return Response(
                    {'detail': 'Barang ini sudah dalam proses serah terima dengan orang lain.'},
                    status=status.HTTP_409_CONFLICT,
                )

            transaksi.status = Transaksi.DISETUJUI
            barang.status = Barang.DALAM_PROSES
            transaksi.save(update_fields=['status', 'diperbarui_pada'])
            barang.save(update_fields=['status', 'diperbarui_pada'])

        elif aksi == 'tolak':
            if barang.penjual != user:
                raise PermissionDenied('Hanya penjual yang dapat menolak transaksi.')

            if not transaksi.bisa_ditolak_oleh(user):
                return Response(
                    {'detail': 'Transaksi tidak dapat ditolak pada status saat ini.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            transaksi.status = Transaksi.DITOLAK
            transaksi.save(update_fields=['status', 'diperbarui_pada'])

            ada_disetujui = Transaksi.objects.filter(
                barang=barang,
                status=Transaksi.DISETUJUI,
            ).exclude(pk=transaksi.pk).exists()

            if not ada_disetujui and barang.status != Barang.SELESAI:
                barang.status = Barang.TERSEDIA
                barang.save(update_fields=['status', 'diperbarui_pada'])

        elif aksi == 'selesai':
            if barang.penjual != user:
                raise PermissionDenied('Hanya penjual yang dapat menyelesaikan transaksi.')

            if not transaksi.bisa_diselesaikan_oleh(user):
                return Response(
                    {'detail': 'Transaksi tidak dapat diselesaikan pada status saat ini.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            transaksi.status = Transaksi.SELESAI
            barang.status = Barang.SELESAI
            transaksi.save(update_fields=['status', 'diperbarui_pada'])
            barang.save(update_fields=['status', 'diperbarui_pada'])

            # Tutup otomatis transaksi MENUNGGU lain pada barang yang sama agar tidak menggantung.
            Transaksi.objects.filter(
                barang=barang,
                status=Transaksi.MENUNGGU,
            ).exclude(pk=transaksi.pk).update(
                status=Transaksi.DITOLAK,
                diperbarui_pada=timezone.now(),
            )

        elif aksi == 'batalkan':
            if not transaksi.bisa_dibatalkan_oleh(user):
                return Response(
                    {'detail': 'Transaksi ini tidak dapat dibatalkan.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            status_awal = transaksi.status
            transaksi.status = Transaksi.DIBATALKAN
            transaksi.save(update_fields=['status', 'diperbarui_pada'])

            if status_awal == Transaksi.DISETUJUI and barang.status != Barang.SELESAI:
                barang.status = Barang.TERSEDIA
                barang.save(update_fields=['status', 'diperbarui_pada'])

        else:
            valid_aksi = ['setujui', 'tolak', 'selesai', 'batalkan']
            return Response(
                {
                    'aksi': [
                        f"Aksi tidak valid. Pilih salah satu dari: {', '.join(valid_aksi)}."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    transaksi.refresh_from_db()
    serializer = TransaksiSerializer(transaksi, context={'request': request})
    return Response(serializer.data)
