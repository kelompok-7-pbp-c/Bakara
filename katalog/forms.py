from django import forms
from django.utils.html import strip_tags
from PIL import Image

from .models import (
    ALLOWED_IMAGE_FORMATS,
    MAX_FOTO_SIZE,
    MAX_HARGA,
    MAX_IMAGE_DIMENSION,
    Barang,
)

class MaxSizeImageField(forms.ImageField):
    """Mengecek batas ukuran berkas sebelum Pillow membuka gambar di to_python()."""

    def to_python(self, data):
        if data is not None and getattr(data, 'size', 0) > MAX_FOTO_SIZE:
            raise forms.ValidationError(
                'Ukuran berkas foto tidak boleh melebihi 5 MB.'
            )
        return super().to_python(data)


class BarangForm(forms.ModelForm):
    foto = MaxSizeImageField(
        label='Foto Barang',
        required=True,
        help_text='Upload foto barang (wajib, format JPG/PNG/WEBP, maks. 5 MB).',
        widget=forms.FileInput(attrs={
            'class': 'form-input',
            'accept': 'image/jpeg,image/png,image/webp',
        }),
        error_messages={
            'required': 'Foto barang wajib diunggah.',
            'invalid': 'Unggah berkas gambar yang valid.',
            'invalid_image': 'Berkas yang diunggah bukan gambar yang valid.',
        },
    )

    class Meta:
        model = Barang
        fields = ['nama', 'deskripsi', 'kategori', 'jenis', 'kondisi', 'harga', 'lokasi', 'foto']
        widgets = {
            'nama': forms.TextInput(attrs={
                'placeholder': 'Contoh: Kalkulator Casio FX-991EX',
                'class': 'form-input',
            }),
            'deskripsi': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Deskripsikan kondisi barang...',
                'class': 'form-input',
            }),
            'kategori': forms.Select(attrs={'class': 'form-input'}),
            'jenis': forms.Select(attrs={'class': 'form-input'}),
            'kondisi': forms.Select(attrs={'class': 'form-input'}),
            'harga': forms.NumberInput(attrs={
                'placeholder': 'Wajib diisi jika dijual, kosongkan jika donasi/pinjam',
                'class': 'form-input',
                'min': 0,
                'max': MAX_HARGA,
            }),
            'lokasi': forms.TextInput(attrs={
                'placeholder': 'Opsional, lokasi bisa disepakati langsung dengan pembeli',
                'class': 'form-input',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.foto:
            self.fields['foto'].required = False

    def clean_nama(self):
        nama = strip_tags(self.cleaned_data.get('nama', '')).strip()
        if not nama:
            raise forms.ValidationError('Nama barang tidak boleh kosong.')
        return nama

    def clean_deskripsi(self):
        return strip_tags(self.cleaned_data.get('deskripsi', '')).strip()

    def clean_lokasi(self):
        return strip_tags(self.cleaned_data.get('lokasi', '')).strip()

    def clean(self):
        cleaned_data = super().clean()
        jenis = cleaned_data.get('jenis')
        harga = cleaned_data.get('harga')

        if jenis in (Barang.DONASI, Barang.PINJAM):
            cleaned_data['harga'] = None
        elif jenis == Barang.JUAL:
            if not harga or harga <= 0:
                self.add_error(
                    'harga',
                    'Barang yang dijual wajib mencantumkan harga lebih dari Rp 0.'
                )
            elif harga > MAX_HARGA:
                self.add_error(
                    'harga',
                    'Harga barang maksimal Rp 2.000.000.000.'
                )

        return cleaned_data

    def clean_foto(self):
        foto = self.cleaned_data.get('foto')
        if not foto:
            if not (self.instance and self.instance.pk and self.instance.foto):
                raise forms.ValidationError('Foto barang wajib diunggah.')
            return self.instance.foto

        # Jika saat edit tidak mengunggah foto baru, langsung pakai foto lama
        if self.instance and self.instance.pk and foto == self.instance.foto:
            return foto

        if foto.size > MAX_FOTO_SIZE:
            raise forms.ValidationError('Ukuran berkas foto tidak boleh melebihi 5 MB.')

        try:
            img = Image.open(foto)
            img_format = (img.format or '').upper()
            width, height = img.size
            img.verify()
        except Exception:
            raise forms.ValidationError('Berkas yang diunggah bukan gambar yang valid.')
        finally:
            if hasattr(foto, 'seek'):
                foto.seek(0)

        if img_format not in ALLOWED_IMAGE_FORMATS:
            raise forms.ValidationError(
                'Format foto harus berupa JPG, PNG, atau WEBP.'
            )
        if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
            raise forms.ValidationError(
                f'Dimensi foto maksimal {MAX_IMAGE_DIMENSION}x{MAX_IMAGE_DIMENSION} piksel.'
            )

        return foto