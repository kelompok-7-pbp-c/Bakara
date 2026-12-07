from django.apps import AppConfig


class MinatConfig(AppConfig):
    """Konfigurasi Django untuk aplikasi pencatatan minat barang."""

    # Gunakan BigAutoField sebagai tipe ID bawaan bagi model tanpa ID khusus.
    default_auto_field = 'django.db.models.BigAutoField'
    # Nama ini dipakai Django untuk menemukan dan menginisialisasi aplikasi.
    name = 'minat'
