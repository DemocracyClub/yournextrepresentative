from auth_helpers.views import GroupRequiredMixin
from candidates.models.auth import TRUSTED_TO_MERGE_GROUP_NAME
from django.contrib import messages
from django.db.models import Prefetch
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import DetailView, ListView, UpdateView
from popolo.models import Membership

from .filters import DuplicateSuggestionFilter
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

    def get_queryset(self):
        self.filter_obj = DuplicateSuggestionFilter(
            data=self.request.GET,
            queryset=super().get_queryset().order_by("-created", "-pk"),
            request=self.request,
        )
        return self.filter_obj.qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_obj"] = self.filter_obj
        context["shortcuts"] = self.filter_obj.shortcuts
        query = self.request.GET.copy()
        query.pop("page", None)
        context["page_querystring"] = query.urlencode()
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
        context["next_url"] = self.request.GET.get("next", "")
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

    def get_success_url(self):
        """
        Return to the page the reviewer came from, if it was provided and is
        safe to redirect to
        """
        next_url = self.request.POST.get("next")
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return next_url
        return super().get_success_url()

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
            extra_tags="do-something-else",
        )
        return response
