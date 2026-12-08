"""Batas percobaan login per akun, dipakai form web dan API mobile.

Throttle DRF menghitung per alamat IP dan bisa dilewati dengan memalsukan header
X-Forwarded-For. Penjaga ini menghitung kegagalan per akun, jadi mengganti IP
tidak menambah jatah tebakan.
"""
import hashlib

from django.core.cache import cache

MAX_FAILURES = 10
WINDOW_SECONDS = 5 * 60
BLOCKED_MESSAGE = 'Terlalu banyak percobaan login gagal. Coba lagi dalam 5 menit.'


def _key(username):
    digest = hashlib.sha256(username.strip().lower().encode('utf-8', 'replace')).hexdigest()
    return f'login-failures:{digest}'


def is_blocked(username):
    return cache.get(_key(username), 0) >= MAX_FAILURES


def record_failure(username):
    key = _key(username)
    if not cache.add(key, 1, WINDOW_SECONDS):
        try:
            cache.incr(key)
        except ValueError:  # kedaluwarsa di antara add() dan incr()
            cache.set(key, 1, WINDOW_SECONDS)


def reset(username):
    cache.delete(_key(username))
