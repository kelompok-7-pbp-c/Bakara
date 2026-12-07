from django.urls import path

from . import views

# Namespace ini membuat URL dapat dipanggil dengan nama seperti
# minat:daftar_peminat dari template maupun view lain.
app_name = 'minat'

# URL fitur minat: melihat daftar, menandai atau membatalkan minat,
# dan melanjutkan minat terpilih menjadi transaksi.
urlpatterns = [
    path('peminat/', views.daftar_peminat, name='daftar_peminat'),
    path('<uuid:barang_id>/tandai/', views.tandai_minat, name='tandai_minat'),
    path('<uuid:barang_id>/batalkan/',
         views.batalkan_minat, name='batalkan_minat'),
    path('<uuid:minat_id>/proses-transaksi/',
         views.proses_transaksi, name='proses_transaksi'),
]
