from datetime import timedelta

from django.utils import timezone

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import CookingLog, CookingStreak, NutritionTarget

from .serializers import (
    CookingHistorySerializer,
    NutritionTargetSerializer,
)

from .views import (
    _week_data,
    _nutrients,
    _badges,
)

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def tracker_dashboard_api(request):
    user = request.user

    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday())

    streak, _ = CookingStreak.objects.get_or_create(
        user=user
    )

    badges = _badges(user, streak)

    return Response({
        "streak": {
            "current": streak.active_streak,
            "longest": streak.longest_streak,
        },
        "week": _week_data(user, monday),
        "nutrients": _nutrients(user, monday),
        "badges": badges,
        "badges_earned": sum(
            1 for badge in badges if badge["earned"]
        ),
    })

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def cooking_history_api(request):
    logs = CookingLog.objects.filter(
        user=request.user
    ).order_by("-cooked_on", "-id")[:5]

    serializer = CookingHistorySerializer(
        logs,
        many=True,
    )

    return Response({
        "success": True,
        "history": serializer.data,
    })

@api_view(["GET", "POST", "DELETE"])
@permission_classes([IsAuthenticated])
def nutrition_target_api(request):

    if request.method == "GET":
        target = NutritionTarget.objects.filter(
            user=request.user
        ).first()

        return Response({
            "success": True,
            "has_target": target is not None,
            "target": (
                NutritionTargetSerializer(target).data
                if target else None
            ),
        })

    if request.method == "DELETE":
        deleted_count, _ = NutritionTarget.objects.filter(
            user=request.user
        ).delete()

        return Response({
            "success": True,
            "message": "Nutrition Target berhasil dihapus.",
            "deleted": deleted_count > 0,
        })

    serializer = NutritionTargetSerializer(
        data=request.data
    )

    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    target, created = NutritionTarget.objects.update_or_create(
        user=request.user,
        defaults=serializer.validated_data,
    )

    return Response({
        "success": True,
        "message": (
            "Nutrition target berhasil disimpan."
            if created
            else "Nutrition target berhasil diperbarui."
        ),
        "target": NutritionTargetSerializer(target).data,
    })