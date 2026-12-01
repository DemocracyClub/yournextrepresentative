import datetime
from typing import Dict, List, Union
from urllib.parse import urlencode

from cached_counts.models import ElectionReport
from django.http import (
    HttpResponse,
    HttpResponseRedirect,
    StreamingHttpResponse,
)
from django.urls import reverse
from django.utils.text import slugify
from django.views import View
from django.views.generic import CreateView, TemplateView

from .csv_fields import csv_fields, get_core_fieldnames
from .filters import (
    create_materialized_membership_filter,
)
from .forms import AdditionalFieldsForm, CSVDownloadReasonForm, grouped_choices
from .models import (
    CSVDownloadLog,
    CSVDownloadReason,
    MaterializedMemberships,
    MaterializedMembershipsQuerySet,
)


class DataFilterMixin:
    def get_queryset(self):
        return MaterializedMemberships.objects.all()

    def get_filter_data(self, **kwargs):
        context = {}
        context["extra_fields"] = []
        additional_fields_form = AdditionalFieldsForm(data=self.request.GET)
        if additional_fields_form.is_valid():
            context["extra_fields"] = additional_fields_form.cleaned_data[
                "extra_fields"
            ]

        context["csv_fields"] = grouped_choices()

        context["additional_fields_form"] = additional_fields_form

        for field_name, field in csv_fields.items():
            if field.core:
                continue
            if field.value_group in self.request.GET.getlist("field_group"):
                context["extra_fields"].append(field_name)

        context["headers"] = get_core_fieldnames() + context["extra_fields"]

        qs = self.get_queryset()
        qs = qs.for_data_table(extra_fields=context["extra_fields"])
        filter_set = create_materialized_membership_filter(
            [
                (field_name, csv_fields[field_name])
                for field_name in context["extra_fields"]
            ]
        )(
            self.request.GET,
            queryset=qs,
        )

        queryset = filter_set.qs
        context["objects"]: Union[
            MaterializedMembershipsQuerySet, List[MaterializedMemberships]
        ] = queryset
        context["filter_set"] = filter_set

        return context


class DataCustomBuilderView(DataFilterMixin, TemplateView):
    """
    A view for presenting all options for getting all data out of this site
    """

    template_name = "data_exports/custom_builder.html"
    PREVIEW_ROWS = 100

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(self.get_filter_data())

        context["total_rows"] = context["objects"].count()
        context["preview_rows"] = context["objects"][: self.PREVIEW_ROWS]
        context["preview_size"] = self.PREVIEW_ROWS

        return context


class DataExportView(DataFilterMixin, View):
    MAX_FILENAME_LENGTH = 100

    def should_block(self, request):
        # block this one very specific query
        # https://app.asana.com/1/1204880536137786/project/1204880927741389/task/1210132746447867?focus=true
        return (
            request.GET.get("election_id") == "parl.2024-07-04"
            and request.GET.get("party_id") == "PP52"
            and request.GET.get("field_group") == "results"
            and request.GET.get("format") == "csv"
            and request.GET.get("extra_fields") == "image"
        )

    def get(self, request, *args, **kwargs):
        if self.should_block(request):
            return HttpResponse("Forbidden", status=403)
        context = self.get_filter_data()
        content_type = "text/csv"
        date_str = datetime.datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        filename_dict = dict(context["filter_set"].data)
        filename_dict.pop("format", None)
        file_str = slugify(
            "__".join(f"{key}_{value}" for key, value in filename_dict.items())
        )
        prefix = "dc-candidates-"
        suffix = f"-{date_str}.csv"
        # Truncate the variable part so the date and extension are preserved
        max_file_str_length = (
            self.MAX_FILENAME_LENGTH - len(prefix) - len(suffix)
        )
        file_str = file_str[:max_file_str_length].rstrip("-_")
        filename = f"{prefix}{file_str}{suffix}"
        headers = {"Content-Disposition": f'attachment; filename="{filename}"'}

        user = request.user if request.user.is_authenticated else None
        CSVDownloadLog.objects.create(user=user, query_params=request.GET)

        return StreamingHttpResponse(
            context["objects"].iter_csv(extra_fields=context["extra_fields"]),
            content_type=content_type,
            headers=headers,
        )


class DataShortcutView(TemplateView):
    template_name = "data_exports/data_home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Get loads of recent elections for this page
        context["charismatic_elections"] = (
            ElectionReport.objects.all().order_by("-election_date")
        )
        context["special_reports"] = [
            {
                "only_by_elections": True,
                "election_type": "local",
                "title": "Local by-elections",
            },
            {
                "only_by_elections": True,
                "election_type": "parl",
                "title": "Parliamentary by-elections",
            },
            {
                "only_by_elections": None,
                "election_type": "",
                "title": "All candidates",
            },
        ]

        return context


def reverse_with_query_params(view_name, query_params, extra: Dict = None):
    url = f"{reverse(view_name)}?{query_params.urlencode()}"
    if not extra:
        return url

    return f"{url}&{urlencode(extra)}"


def get_download_url(query_params):
    filter_class = create_materialized_membership_filter(csv_fields.items())
    allowed_params = {
        *filter_class.base_filters,
        *AdditionalFieldsForm().fields,
        "format",
        "field_group",
    }
    query_params = query_params.copy()
    for key in list(query_params.keys()):
        if not query_params[key]:
            del query_params[key]
        if key not in allowed_params:
            del query_params[key]
    return reverse_with_query_params("data_export", query_params)


class CSVDownloadReasonView(CreateView):
    model = CSVDownloadReason
    form_class = CSVDownloadReasonForm
    template_name = "data_exports/download_reason.html"

    def get(self, request, *args, **kwargs):
        if (
            request.user.is_authenticated
            and CSVDownloadReason.objects.filter(user=request.user).exists()
        ):
            url = reverse("data_export")
            url = f"{url}?{self.request.GET.urlencode()}"
            return HttpResponseRedirect(url)
        return super().get(request, *args, **kwargs)

    def get_form_kwargs(self):
        """
        Pass `user` into the form so __init__ can pop or require email.
        """
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_success_url(self):
        return reverse_with_query_params("download_thanks", self.request.GET)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["download_url"] = get_download_url(self.request.GET)
        return context

    def form_valid(self, form):
        """
        Attach the user (if authenticated) and clear email if it's been popped.
        """
        self.object = form.save(commit=False)
        if self.request.user.is_authenticated:
            self.object.user = self.request.user
            # ensure we don't keep an email on authenticated submissions
            self.object.email = ""
        # otherwise, .email was filled in by the form
        self.object.save()
        return super().form_valid(form)


class CSVDownloadThanksView(TemplateView):
    template_name = "data_exports/download_thanks.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["download_url"] = get_download_url(self.request.GET)
        return context
