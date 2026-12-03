from django.urls import path
from . import api_views

urlpatterns = [
    path(
        "dashboard/",
        api_views.tracker_dashboard_api,
        name="dashboard_api",
    ),
    path(
        "history/",
        api_views.cooking_history_api,
        name="history_api",
    ),
    path(
        "nutrition-target/",
        api_views.nutrition_target_api,
        name="nutrition_target_api",
    ),
]