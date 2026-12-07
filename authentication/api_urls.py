from django.urls import path
from rest_framework.authtoken import views as authtoken_views

from . import api_views

urlpatterns = [
    path(
        "register/",
        api_views.register_api,
        name="api-register",
    ),
    path(
        "auth/token/",
        authtoken_views.obtain_auth_token,
        name="api-token-auth",
    ),
    path(
        "auth/logout/",
        api_views.logout_api,
        name="api-token-logout",
    ),
    path(
        "profile/",
        api_views.profile_api,
        name="api-profile",
    ),
]
