from django.urls import path
from . import api_views

app_name = 'authentication_api'

urlpatterns = [
    path('auth/csrf/', api_views.api_csrf, name='api_csrf'),
    
    # Endpoint Login & Register (mendukung format biasa & token)
    path('auth/login/', api_views.api_login, name='api_login'),
    path('auth/token/', api_views.api_login, name='api_token_auth'),
    path('auth/register/', api_views.api_register, name='api_register'),
    path('auth/token/register/', api_views.api_register, name='api_token_register'),
    
    # Logout & Profile
    path('auth/logout/', api_views.api_logout, name='api_logout'),
    path('auth/profile/', api_views.api_profile, name='api_profile'),

    # Endpoint SSO UI Mobile (PKCE Flow)
    path('auth/sso/login/', api_views.api_sso_login, name='api_sso_login'),
    path('auth/sso/token/', api_views.api_sso_token, name='api_sso_token'),
]