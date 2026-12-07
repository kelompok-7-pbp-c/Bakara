from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render

from authentication.models import Profile
from transaksi.models import Transaksi


def show_beranda(request):
    context = {
        'brand_name': 'Bakara',
    }
    return render(request, 'beranda.html', context)

@login_required
def show_profil(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    return render(request, 'profil.html', {'profile': profile})

def show_tentang(request):
    context = {
        'brand_name': 'Bakara',
    }
    return render(request, 'tentang.html', context)

def show_kebijakan_privasi(request):
    context = {
        'brand_name': 'Bakara',
    }
    return render(request, 'kebijakan_privasi.html', context)

def show_bantuan(request):
    context = {
        'brand_name': 'Bakara',
    }
    return render(request, 'bantuan.html', context)

def show_notifikasi(request):
    context = {
        'brand_name': 'Bakara',
    }
    return render(request, 'notifikasi.html', context)