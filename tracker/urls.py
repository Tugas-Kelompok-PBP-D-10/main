from django.urls import path, include
from . import views

app_name = "tracker"

urlpatterns = [
    path("", views.tracker_view, name="tracker"),
    path(
        "complete/",
        views.complete_cooking,
        name="complete_cooking",
    ),
    path("api/", include("tracker.api_urls")),
]