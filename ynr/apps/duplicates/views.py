from auth_helpers.views import GroupRequiredMixin
from candidates.models.auth import TRUSTED_TO_MERGE_GROUP_NAME
from django.contrib import messages
from django.db.models import Prefetch
from django.urls import reverse_lazy
from django.views.generic import DetailView, ListView, UpdateView
from popolo.models import Membership

from .forms import RejectionForm
from .helpers import get_previous_rejections
from .models import DuplicateSuggestion


class OpenSuggestionQuerysetMixin:
    def get_queryset(self):
        """
        Only display suggestions that are open
        """
        return (
            DuplicateSuggestion.objects.open()
            .select_related("person", "other_person", "user")
            .prefetch_related(
                Prefetch(
                    "person__memberships",
                    Membership.objects.all().select_related("ballot", "party"),
                ),
                Prefetch(
                    "other_person__memberships",
                    Membership.objects.all().select_related("ballot", "party"),
                ),
                "person__other_names",
                "other_person__other_names",
            )
        )


class DuplicateSuggestionListView(
    OpenSuggestionQuerysetMixin, GroupRequiredMixin, ListView
):
    model = DuplicateSuggestion
    required_group_name = TRUSTED_TO_MERGE_GROUP_NAME
    paginate_by = 50

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        object_list = context["object_list"]

        pairs = [(obj.person_id, obj.other_person_id) for obj in object_list]
        rejection_map = get_previous_rejections(pairs)

        for obj in object_list:
            obj.previous_rejections = rejection_map.get(
                (obj.person_id, obj.other_person_id), []
            )

        return context


class DuplicateSuggestionDetailView(
    OpenSuggestionQuerysetMixin, GroupRequiredMixin, DetailView
):
    model = DuplicateSuggestion
    required_group_name = TRUSTED_TO_MERGE_GROUP_NAME

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        obj = context["object"]
        pair = (obj.person_id, obj.other_person_id)
        obj.previous_rejections = get_previous_rejections([pair])[pair]
        return context


class RejectSuggestion(GroupRequiredMixin, UpdateView):
    http_method_names = ["post"]
    form_class = RejectionForm
    required_group_name = TRUSTED_TO_MERGE_GROUP_NAME
    model = DuplicateSuggestion
    success_url = reverse_lazy("duplicate-list")
    success_message = "Duplicate rejected"

    def get_queryset(self):
        """
        Ensures only open suggestions can be rejected
        """
        return DuplicateSuggestion.objects.open()

    def form_valid(self, form):
        """
        Adds success message
        """
        response = super().form_valid(form)
        msg = f"Duplicate between {self.object.person.name} and {self.object.other_person.name} was rejected"
        messages.add_message(
            request=self.request,
            level=messages.SUCCESS,
            message=msg,
            extra_tags="safe do-something-else",
        )
        return response
