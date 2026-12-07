from rest_framework import serializers

from transaksi.models import Transaksi

from katalog.models import Barang
from .models import MinatBarang
from .queries import STATUS_TRANSAKSI_AKTIF


class MinatBarangSerializer(serializers.ModelSerializer):
    barang_nama = serializers.CharField(source='barang.nama', read_only=True)
    penjual_id = serializers.UUIDField(source='barang.penjual_id', read_only=True)
    penjual_username = serializers.CharField(source='barang.penjual.username', read_only=True)
    pembeli_username = serializers.CharField(source='pembeli.username', read_only=True)
    peran = serializers.SerializerMethodField()
    nama_kontak = serializers.SerializerMethodField()
    whatsapp = serializers.SerializerMethodField()
    whatsapp_link = serializers.SerializerMethodField()
    line_id = serializers.SerializerMethodField()
    barang_status = serializers.CharField(source='barang.status', read_only=True)
    transaksi_status = serializers.SerializerMethodField()
    bisa_diproses = serializers.SerializerMethodField()
    bisa_dibatalkan = serializers.SerializerMethodField()
    barang_jenis_label = serializers.SerializerMethodField()
    barang_harga_display = serializers.ReadOnlyField(source='barang.harga_display')
    barang_foto_url = serializers.SerializerMethodField()

    class Meta:
        model = MinatBarang
        fields = [
            'id', 'barang', 'barang_nama', 'penjual_id', 'penjual_username',
            'pembeli', 'pembeli_username', 'dibuat_pada', 'peran',
            'nama_kontak', 'whatsapp', 'whatsapp_link', 'line_id',
            'barang_status', 'transaksi_status', 'bisa_diproses', 'bisa_dibatalkan',
            'barang_jenis_label', 'barang_harga_display', 'barang_foto_url',
        ]
        read_only_fields = fields

    def get_barang_jenis_label(self, obj):
        # Sama dengan label di TransaksiSerializer agar kartu di app seragam.
        return {
            Barang.DONASI: 'Donasi',
            Barang.PINJAM: 'Pinjam',
            Barang.JUAL: 'Jual',
        }.get(obj.barang.jenis, obj.barang.jenis)

    def get_barang_foto_url(self, obj):
        if not obj.barang.foto:
            return ''
        try:
            request = self.context.get('request')
            if request is not None:
                return request.build_absolute_uri(obj.barang.foto.url)
            return obj.barang.foto.url
        except ValueError:
            return ''

    def _kontak(self, obj):
        request = self.context.get('request')
        if request is None:
            return None
        user = obj.barang.penjual if obj.pembeli_id == request.user.id else obj.pembeli
        return getattr(user, 'profile', None)

    def get_peran(self, obj):
        request = self.context.get('request')
        if request is None:
            return ''
        return 'pembeli' if obj.pembeli_id == request.user.id else 'penjual'

    def get_nama_kontak(self, obj):
        profile = self._kontak(obj)
        if profile is None:
            request = self.context.get('request')
            user = obj.barang.penjual if request and obj.pembeli_id == request.user.id else obj.pembeli
            return user.username
        return profile.full_name or profile.user.username

    def get_whatsapp(self, obj):
        profile = self._kontak(obj)
        return profile.whatsapp if profile else ''

    def get_whatsapp_link(self, obj):
        profile = self._kontak(obj)
        return profile.whatsapp_link if profile else ''

    def get_line_id(self, obj):
        profile = self._kontak(obj)
        return profile.line_id if profile else ''

    # Status transaksi diambil dari anotasi queries.daftar_minat_aktif() jika
    # tersedia, dan dihitung langsung untuk objek tanpa anotasi (mis. baru dibuat).
    def get_transaksi_status(self, obj):
        if hasattr(obj, 'transaksi_status'):
            return obj.transaksi_status or ''
        terbaru = Transaksi.objects.filter(
            barang_id=obj.barang_id, pembeli_id=obj.pembeli_id,
        ).order_by('-dibuat_pada').values_list('status', flat=True).first()
        return terbaru or ''

    def _barang_punya_transaksi_aktif(self, obj):
        if hasattr(obj, 'barang_punya_transaksi_aktif'):
            return obj.barang_punya_transaksi_aktif
        return Transaksi.objects.filter(
            barang_id=obj.barang_id, status__in=STATUS_TRANSAKSI_AKTIF,
        ).exists()

    def get_bisa_diproses(self, obj):
        """Penjual boleh memilih peminat ini (sama dengan aturan web)."""
        if self.get_peran(obj) != 'penjual':
            return False
        return (
            obj.barang.status == Barang.TERSEDIA
            and not self._barang_punya_transaksi_aktif(obj)
        )

    def get_bisa_dibatalkan(self, obj):
        """Pembeli boleh membatalkan minat selama belum ada transaksi aktif."""
        if self.get_peran(obj) != 'pembeli':
            return False
        return self.get_transaksi_status(obj) not in STATUS_TRANSAKSI_AKTIF
