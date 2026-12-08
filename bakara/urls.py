"""
URL configuration for re_ui project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('main.urls')),
    path('auth/', include('authentication.urls')),
    path('katalog/', include('katalog.urls')),
    path('minat/', include('minat.urls')),
    path('transaksi/', include('transaksi.urls')),
    path('review/', include('review.urls')),
    path('api/v1/', include('katalog.api_urls')),
    path('api/v1/', include('transaksi.api_urls')),
    path('api/v1/', include('review.api_urls')),
    path('api/v1/', include('minat.api_urls')),
    path('api/v1/', include('authentication.api_urls')),
]

if settings.DEBUG:
    urlpatterns += [
        path('api-auth/', include('rest_framework.urls')),
    ]

# Tetap layani /media/ saat DEBUG=False di PWS (container tunggal tanpa reverse-proxy media mapping)
urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]