from urllib.parse import urlencode

import django_filters
from candidates.models import LoggedAction
from candidates.models.db import ActionType, EditType
from dateutil.relativedelta import relativedelta
from django import forms
from django.utils import timezone
from elections.filters import DSLinkWidget
from moderation_queue.review_required_helper import REVIEW_TYPES


def get_action_types():
    return ActionType.choices


def get_version_fields():
    return [
        ("name", "Name"),
        ("honorific_suffix", "Suffix"),
        ("gender", "Gender"),
        ("birth_date", "Birth Date"),
        ("email", "Email"),
        ("twitter_username", "Twitter Profile"),
        ("mastodon_username", "Mastodon Profile"),
        ("facebook_page_url", "Facebook Page URL"),
        ("facebook_personal_url", "Facebook Personal URL"),
        ("favourite_biscuits", "Favourite Biscuits"),
        ("linkedin_url", "LinkedIn URL"),
        ("other_name", "Other Name"),
        ("biography", "Statement to Voters"),
        ("party_ppc_page_url", "Party Candidate Page URL"),
        ("wikipedia_url", "Wikipedia URL"),
        ("homepage_url", "Homepage URL"),
        ("image_url", "Image URL"),
        ("image_copyright", "Image Copyright"),
        ("blog_url", "Blog URL"),
        ("instagram_url", "Instagram URL"),
        ("youtube_profile", "YouTube Profile"),
        ("threads_url", "Threads URL"),
        ("blue_sky_url", "Bluesky URL"),
        ("other_url", "Other URL"),
        ("tiktok_url", "TikTok URL"),
    ]


class LoggedActionAPIFilter(django_filters.FilterSet):
    created = django_filters.DateFilter(lookup_expr="gte")

    class Meta:
        model = LoggedAction
        fields = ["action_type", "created"]

    action_type = django_filters.MultipleChoiceFilter(choices=get_action_types)


class RecentChangesFilterForm(forms.Form):
    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        if start_date and end_date and end_date < start_date:
            self.add_error("end_date", "End date can't be before start date")
        return cleaned_data


class LoggedActionRecentChangesFilter(django_filters.FilterSet):
    """
    For filtering the recent changes page
    """

    class Meta:
        model = LoggedAction
        form = RecentChangesFilterForm
        fields = [
            "action_type",
            "version_fields",
            "flagged_type",
            "edit_type",
            "username",
        ]

    flagged_type = django_filters.ChoiceFilter(
        choices=[
            (t.type, t.label)
            for t in REVIEW_TYPES
            if not t.type.startswith("no_review_")
        ],
        widget=DSLinkWidget(),
    )

    version_fields = django_filters.ChoiceFilter(
        choices=get_version_fields,
        widget=DSLinkWidget(),
        lookup_expr="icontains",
    )

    edit_type = django_filters.ChoiceFilter(
        choices=[(edit_type.name, edit_type.value) for edit_type in EditType],
        widget=DSLinkWidget(),
    )

    action_type = django_filters.MultipleChoiceFilter(choices=get_action_types)

    username = django_filters.CharFilter(
        label="User name", method="filter_username"
    )

    start_date = django_filters.DateFilter(
        label="Start date",
        field_name="created__date",
        lookup_expr="gte",
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    end_date = django_filters.DateFilter(
        label="End date",
        field_name="created__date",
        lookup_expr="lte",
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def filter_username(self, queryset, name, value):
        return queryset.filter(user__username=value)


def recent_changes_filter_data(querydict, today=None):
    """
    Returns a copy of the query data, defaulting the date range to between
    1 month ago and today. The defaults are only applied if the date params
    are absent, so submitting the form with empty dates removes the limit.
    """
    today = today or timezone.localdate()
    data = querydict.copy()
    if "start_date" not in data:
        data["start_date"] = (today - relativedelta(weeks=2)).isoformat()
    if "end_date" not in data:
        data["end_date"] = today.isoformat()
    return data


def recent_changes_filter_shortcuts(request):
    shortcut_list = [
        {
            "name": "humans_only",
            "label": "Humans only",
            "query": {"edit_type": "USER"},
        }
    ]

    query = dict(request.GET)
    shortcuts = {"list": shortcut_list}
    for shortcut in shortcuts["list"]:
        shortcut["querystring"] = urlencode(shortcut["query"], doseq=True)
        if shortcut["query"] == query:
            shortcut["active"] = True
            shortcuts["active"] = shortcut
    return shortcuts
