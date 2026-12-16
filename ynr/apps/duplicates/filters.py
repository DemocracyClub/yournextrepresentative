import django_filters
from django.db.models import Q
from django.utils.http import urlencode
from elections.filters import DSLinkWidget
from elections.models import Election
from moderation_queue.filters import string_to_boolean
from popolo.models import Membership

from .models import DuplicateSuggestion


def get_election_dates():
    """
    Returns election dates to filter duplicate suggestions by. To keep the
    number of choices down this is limited to elections that have a candidate
    from an open suggestion.
    """
    people_ids = DuplicateSuggestion.objects.open().values("person_id")
    other_people_ids = DuplicateSuggestion.objects.open().values(
        "other_person_id"
    )
    return (
        Election.objects.filter(
            Q(ballot__membership__person_id__in=people_ids)
            | Q(ballot__membership__person_id__in=other_people_ids)
        )
        .values_list("election_date", "election_date")
        .distinct()
        .order_by("-election_date")
    )


class DuplicateSuggestionFilter(django_filters.FilterSet):
    """
    Allows the DuplicateSuggestion list to be filtered by the elections that
    either person in the suggestion is standing in.
    """

    BOOLEAN_CHOICES = [(None, "---------"), ("True", "Yes"), ("False", "No")]

    election_date = django_filters.TypedChoiceFilter(
        choices=get_election_dates,
        method="filter_election_date",
        label="Election date",
        widget=DSLinkWidget,
    )

    current_election = django_filters.TypedChoiceFilter(
        choices=BOOLEAN_CHOICES,
        coerce=string_to_boolean,
        method="filter_current_election",
        label="Candidates in a 'current' election",
        widget=DSLinkWidget,
    )

    # Newest first is the default, applied by the view's base queryset
    sort = django_filters.ChoiceFilter(
        choices=[("newest", "Newest first"), ("oldest", "Oldest first")],
        empty_label=None,
        method="filter_sort",
        label="Sort by",
        widget=DSLinkWidget,
    )

    class Meta:
        model = DuplicateSuggestion
        fields = ["election_date", "current_election", "sort"]

    @staticmethod
    def _either_person_in(queryset, **membership_filters):
        """
        Filter to suggestions where either person has a membership matching
        the given filters. Subqueries are used to avoid duplicate rows.
        """
        person_ids = Membership.objects.filter(**membership_filters).values(
            "person_id"
        )
        return queryset.filter(
            Q(person_id__in=person_ids) | Q(other_person_id__in=person_ids)
        )

    def filter_election_date(self, queryset, name, value):
        if not value:
            return queryset
        return self._either_person_in(
            queryset, ballot__election__election_date=value
        )

    def filter_current_election(self, queryset, name, value):
        if value is None:
            return queryset
        if value:
            return self._either_person_in(
                queryset, ballot__election__current=True
            )
        # "No" means neither person is standing in a current election
        current_person_ids = Membership.objects.filter(
            ballot__election__current=True
        ).values("person_id")
        return queryset.exclude(
            Q(person_id__in=current_person_ids)
            | Q(other_person_id__in=current_person_ids)
        )

    def __init__(self, data=None, *args, **kwargs):
        # Keep the submitted params so we can tell what the user chose,
        # as opposed to the default sort we add so that it renders selected
        self.submitted_data = data
        if data is not None:
            data = data.copy()
            if not data.get("sort"):
                data["sort"] = "newest"
        super().__init__(data, *args, **kwargs)

    @property
    def is_filtered(self):
        """
        True if any filter is applied. Unlike `self.data`, this ignores
        unrelated params such as `page`.
        """
        return any(self.submitted_data.get(name) for name in self.filters)

    def filter_sort(self, queryset, name, value):
        if value == "oldest":
            return queryset.order_by("created", "pk")
        return queryset.order_by("-created", "-pk")

    @property
    def shortcuts(self):
        shortcut_list = [
            {
                "name": "current_election",
                "label": "In a current election",
                "query": {"current_election": ["True"]},
            },
        ]

        query = {k: v for k, v in self.request.GET.lists() if k != "page"}
        shortcuts = {"list": shortcut_list}
        for shortcut in shortcuts["list"]:
            shortcut["querystring"] = urlencode(shortcut["query"], doseq=True)
            if shortcut["query"] == query:
                shortcut["active"] = True
                shortcuts["active"] = shortcut
        return shortcuts
