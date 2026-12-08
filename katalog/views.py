from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from minat.models import MinatBarang

from .forms import BarangForm
from .models import Barang

VALID_KATEGORI = {choice[0] for choice in Barang.KATEGORI_CHOICES}
VALID_JENIS = {choice[0] for choice in Barang.JENIS_CHOICES}
VALID_SORTS = {'-dibuat_pada', 'dibuat_pada', 'nama', 'harga', '-harga'}


def show_katalog(request):
    """Menampilkan halaman katalog barang dengan fitur filter, search, dan sorting."""
    raw_kategori = request.GET.get('kategori', '').strip()
    raw_jenis = request.GET.get('jenis', '').strip()
    q = request.GET.get('q', '').strip()
    raw_sort = request.GET.get('sort', '-dibuat_pada').strip()

    kategori = raw_kategori if raw_kategori in VALID_KATEGORI else ''
    jenis = raw_jenis if raw_jenis in VALID_JENIS else ''
    sort = raw_sort if raw_sort in VALID_SORTS else '-dibuat_pada'

    barang_list = Barang.objects.visible_for(request.user).filter_katalog(
        kategori=kategori or None,
        jenis=jenis or None,
        search_query=q or None,
        sort=sort,
    )

    context = {
        'brand_name': 'Bakara',
        'barang_list': barang_list,
        'kategori_choices': Barang.KATEGORI_CHOICES,
        'jenis_choices': Barang.JENIS_CHOICES,
        'filter_kategori': kategori,
        'filter_jenis': jenis,
        'search_query': q,
        'current_sort': sort,
        'total_barang': barang_list.count(),
    }
    return render(request, 'katalog/katalog.html', context)


def detail_barang(request, pk):
    """Menampilkan detail spesifik suatu barang beserta data profil penjual."""
    barang = get_object_or_404(
        Barang.objects.select_related('penjual__profile'), pk=pk
    )

    sudah_berminat = False
    minat_obj = None
    if request.user.is_authenticated and request.user != barang.penjual:
        minat_obj = MinatBarang.objects.filter(
            barang=barang, pembeli=request.user
        ).first()
        sudah_berminat = minat_obj is not None

    context = {
        'brand_name': 'Bakara',
        'barang': barang,
        'sudah_berminat': sudah_berminat,
        'minat_obj': minat_obj,
    }
    return render(request, 'katalog/detail_barang.html', context)


@login_required
def tambah_barang(request):
    """Menangani penambahan listing barang baru (form biasa dengan redirect)."""
    if request.method == 'POST':
        form = BarangForm(request.POST, request.FILES)
        if form.is_valid():
            barang = form.save(commit=False)
            barang.penjual = request.user
            barang.save()
            messages.success(
                request, f'Barang "{barang.nama}" berhasil dipublikasikan.'
            )
            return redirect('katalog:detail_barang', pk=barang.pk)
    else:
        form = BarangForm()

    context = {
        'brand_name': 'Bakara',
        'form': form,
        'mode': 'tambah',
        'page_title': 'Upload Barang',
    }
    return render(request, 'katalog/form_barang.html', context)


@login_required
@require_POST
def tambah_barang_ajax(request):
    """Endpoint AJAX: tambah barang via fetch(). Return JSON 201 jika berhasil, 400 jika invalid."""
    form = BarangForm(request.POST, request.FILES)
    if form.is_valid():
        barang = form.save(commit=False)
        barang.penjual = request.user
        barang.save()
        return JsonResponse({
            'id': str(barang.id),
            'nama': barang.nama,
            'kategori': barang.get_kategori_display(),
            'jenis': barang.jenis,
            'jenis_label': barang.get_jenis_display(),
            'kondisi': barang.get_kondisi_display(),
            'status': barang.status,
            'harga': barang.harga,
            'harga_display': barang.harga_display,
            'lokasi': barang.lokasi,
            'foto_url': barang.foto_url,
            'detail_url': f'/katalog/{barang.id}/',
        }, status=201)

    return JsonResponse({'errors': form.errors}, status=400)


@login_required
def edit_barang(request, pk):
    """Menangani pengeditan barang jika user adalah pemilik atau staff/moderator."""
    if request.method == 'POST':
        with transaction.atomic():
            barang = get_object_or_404(Barang.objects.select_for_update(), pk=pk)
            if not barang.bisa_diedit_oleh(request.user):
                raise PermissionDenied(
                    'Kamu tidak memiliki izin untuk mengedit barang ini.'
                )
            if not barang.bisa_dimodifikasi:
                messages.error(
                    request,
                    'Barang tidak dapat diubah karena sedang dalam proses atau memiliki riwayat transaksi.',
                )
                return redirect('katalog:detail_barang', pk=barang.pk)

            form = BarangForm(request.POST, request.FILES, instance=barang)
            if form.is_valid():
                form.save()
                is_moderator = (
                    (request.user.is_staff or request.user.is_superuser)
                    and request.user != barang.penjual
                )
                if is_moderator:
                    messages.warning(
                        request,
                        f'Data barang "{barang.nama}" telah diperbarui oleh Moderator.',
                    )
                else:
                    messages.success(
                        request,
                        f'Perubahan pada "{barang.nama}" berhasil disimpan.',
                    )
                return redirect('katalog:detail_barang', pk=barang.pk)
    else:
        barang = get_object_or_404(Barang, pk=pk)
        if not barang.bisa_diedit_oleh(request.user):
            raise PermissionDenied(
                'Kamu tidak memiliki izin untuk mengedit barang ini.'
            )
        if not barang.bisa_dimodifikasi:
            messages.error(
                request,
                'Barang tidak dapat diubah karena sedang dalam proses atau memiliki riwayat transaksi.',
            )
            return redirect('katalog:detail_barang', pk=barang.pk)
        form = BarangForm(instance=barang)

    context = {
        'brand_name': 'Bakara',
        'form': form,
        'mode': 'edit',
        'page_title': f'Edit: {barang.nama}',
        'barang': barang,
    }
    return render(request, 'katalog/form_barang.html', context)


@login_required
@require_POST
def hapus_barang(request, pk):
    """Menangani penghapusan barang jika user adalah pemilik atau staff/moderator."""
    with transaction.atomic():
        barang = get_object_or_404(Barang.objects.select_for_update(), pk=pk)
        if not barang.bisa_dihapus_oleh(request.user):
            raise PermissionDenied(
                'Kamu tidak memiliki izin untuk menghapus barang ini.'
            )

        if not barang.bisa_dimodifikasi:
            messages.error(
                request,
                'Barang tidak dapat dihapus karena sedang dalam proses atau memiliki riwayat transaksi.',
            )
            return redirect('katalog:detail_barang', pk=barang.pk)

        nama_barang = barang.nama
        is_moderator = (
            (request.user.is_staff or request.user.is_superuser)
            and request.user != barang.penjual
        )
        barang.delete()

    if is_moderator:
        messages.warning(
            request, f'Barang "{nama_barang}" telah dihapus oleh Moderator.'
        )
    else:
        messages.success(request, f'Listing "{nama_barang}" berhasil dihapus.')

    return redirect('katalog:show_katalog')


def katalog_json(request):
    """Mengembalikan data barang dalam format JSON beserta info profil penjual."""
    kategori = request.GET.get('kategori', '').strip()
    jenis = request.GET.get('jenis', '').strip()
    q = request.GET.get('q', '').strip()
    sort = request.GET.get('sort', '-dibuat_pada').strip()

    qs = Barang.objects.visible_for(request.user).filter_katalog(
        kategori=kategori or None,
        jenis=jenis or None,
        search_query=q or None,
        sort=sort,
    )

    data = []
    for b in qs:
        profile = getattr(b.penjual, 'profile', None)
        fakultas_fn = getattr(profile, 'get_faculty_display', None) if profile else None
        fakultas_val = fakultas_fn() if callable(fakultas_fn) else ''
        data.append({
            'id': str(b.id),
            'nama': b.nama,
            'kategori': b.get_kategori_display(),
            'jenis': b.jenis,
            'jenis_label': b.get_jenis_display(),
            'kondisi': b.get_kondisi_display(),
            'status': b.status,
            'status_display': b.get_status_display(),
            'harga': b.harga,
            'harga_display': b.harga_display,
            'lokasi': b.lokasi,
            'foto_url': b.foto_url if b.foto else None,
            'penjual': {
                'username': b.penjual.username,
                'nama': getattr(profile, 'full_name', '') or b.penjual.username,
                'fakultas': fakultas_val,
                'angkatan': getattr(profile, 'angkatan', None),
            },
            'dibuat_pada': b.dibuat_pada.isoformat(),
            'detail_url': f'/katalog/{b.id}/',
        })

    return JsonResponse(data, safe=False)