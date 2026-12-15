from django.urls import path

from .views import (
    DuplicateSuggestionDetailView,
    DuplicateSuggestionListView,
    RejectSuggestion,
)

urlpatterns = [
    path(
        "<int:pk>/",
        DuplicateSuggestionDetailView.as_view(),
        name="duplicate-detail",
    ),
    path(
        "<int:pk>/reject", RejectSuggestion.as_view(), name="duplicate-reject"
    ),
    path("", DuplicateSuggestionListView.as_view(), name="duplicate-list"),
]
