from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount

from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .forms import RegisterForm


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def register_api(request):
    if request.data.get("privacy_consent") is not True:
        return Response({
            "success": False,
            "errors": {
                "privacy_consent": [
                    "Persetujuan penggunaan data akun wajib diberikan."
                ],
            },
        }, status=status.HTTP_400_BAD_REQUEST)

    form = RegisterForm(request.data)

    if form.is_valid():
        user = form.save()

        return Response({
            "success": True,
            "message": "Registrasi berhasil.",
            "username": user.username,
        }, status=status.HTTP_201_CREATED)

    return Response({
        "success": False,
        "errors": dict(form.errors),
    }, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def profile_api(request):
    user = request.user

    email_verified = EmailAddress.objects.filter(
        user=user,
        primary=True,
        verified=True,
    ).exists()

    google_connected = SocialAccount.objects.filter(
        user=user,
        provider="google",
    ).exists()

    return Response({
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "email_verified": email_verified,
        "google_connected": google_connected,
    })


@api_view(["POST"])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def logout_api(request):
    request.auth.delete()

    return Response(status=status.HTTP_204_NO_CONTENT)
