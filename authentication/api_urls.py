from django.urls import path

from . import api_views

app_name = 'authentication_api'

urlpatterns = [
    path('auth/csrf/', api_views.api_csrf, name='api_csrf'),
    path('auth/login/', api_views.api_login, name='api_login'),
    path('auth/register/', api_views.api_register, name='api_register'),
    path('auth/logout/', api_views.api_logout, name='api_logout'),
    path('auth/profile/', api_views.api_profile, name='api_profile'),
    path('auth/sso/login/', api_views.api_sso_login, name='api_sso_login'),
    path('auth/sso/exchange/', api_views.api_sso_exchange, name='api_sso_exchange'),
    # Mobile (token, Tutorial 10)
    path('auth/token/', api_views.api_token_login, name='api_token_login'),
    path('auth/token/register/', api_views.api_token_register, name='api_token_register'),
    path('auth/sso/token/', api_views.api_sso_token, name='api_sso_token'),
]
