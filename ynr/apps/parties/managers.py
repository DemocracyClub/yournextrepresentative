import re

from django.db import models
from django.db.models import Prefetch
from django.utils import timezone

from .constants import JOINT_DESCRIPTION_REGEX


class PartyQuerySet(models.QuerySet):
    def active_for_date(self, date=None):
        if not date:
            date = timezone.now()
        qs = self.filter(date_registered__lte=date)
        return qs.filter(
            models.Q(date_deregistered__gte=date)
            | models.Q(date_deregistered=None)
        )

    def active_in_last_year(self, date=None):
        """
        Return a PartyQuerySet of instances that have been active any time
        within a year of the given date.
        """

        date = date or timezone.now()
        last_year = date - timezone.timedelta(days=365)
        return self.filter(date_registered__lt=date).filter(
            models.Q(date_deregistered=None)
            | models.Q(date_deregistered__gte=last_year)
        )

    def current(self):
        return self.active_for_date()

    def register(self, register):
        register = register.upper()
        return self.filter(
            models.Q(register=register) | models.Q(register=None)
        )

    def order_by_memberships(self, date=None, nocounts=False):
        qs = self
        if date:
            qs = qs.filter(membership__ballot__election__election_date=date)
            qs = qs.annotate(
                candidate_count=models.Count("membership")
            ).order_by("-candidate_count", "name")

        if nocounts:
            qs = qs.filter(
                ~models.Q(membership__ballot__election__election_date=date)
            ).annotate(candidate_count=models.Value(0, models.IntegerField()))

        return qs

    def party_choices(
        self,
        include_descriptions=True,
        exclude_deregistered=False,
        include_description_ids=False,
        include_non_current=True,
        extra_party_ids=None,
        only_active_descriptions=False,
        extra_description_ids=None,
    ):
        # For various reasons, we've found it's best to order the
        # parties by those that have the most candidates - this means
        # that the commonest parties to select are at the top of the
        # drop down.  The logic here tries to build such an ordered
        # list of candidates if there are enough that such an ordering
        # makes sense.  Otherwise the fallback is to rank
        # alphabetically.

        party_filter_kwargs = {}
        party_order_by = ["name"]
        if include_non_current:
            party_order_by.insert(0, "-total_candidates")
        else:
            party_filter_kwargs["current_candidates__gt"] = 0
            party_order_by.insert(0, "-current_candidates")

        parties_current_qs = (
            self.filter(**party_filter_kwargs)
            .order_by(*party_order_by)
            .only("date_deregistered", "name", "ec_id", "register")
        )
        if not extra_party_ids:
            extra_party_ids = []
        if isinstance(extra_party_ids, tuple):
            extra_party_ids = list(extra_party_ids)
        extra_party_ids.append("ynmp-party:2")
        extra_qs = self.model.objects.filter(ec_id__in=extra_party_ids)
        parties_current_qs = extra_qs | parties_current_qs

        if include_descriptions:
            from .models import PartyDescription

            descriptions_qs = PartyDescription.objects.all()

            if only_active_descriptions:
                # Descriptions in extra_description_ids are kept even if
                # inactive, so a form can still show inactive descriptions
                # assigned some other way
                description_filter = models.Q(active=True)
                if extra_description_ids:
                    description_filter |= models.Q(pk__in=extra_description_ids)
                descriptions_qs = descriptions_qs.filter(description_filter)

            parties_current_qs = parties_current_qs.prefetch_related(
                Prefetch(
                    "descriptions",
                    queryset=descriptions_qs,
                    to_attr="description_choices",
                )
            )

        result = [("", "")]

        for party in parties_current_qs:
            if (
                party.date_deregistered
                and party.is_deregistered
                and exclude_deregistered
            ):
                continue
            if include_descriptions and party.description_choices:
                names = [
                    (
                        party.ec_id,
                        {
                            "label": party.format_name,
                            "register": party.register or "all",
                        },
                    )
                ]
                for description in party.description_choices:
                    joint_text = re.compile(JOINT_DESCRIPTION_REGEX, re.I)
                    party_id_str = str(party.ec_id)
                    if include_description_ids:
                        party_id_str = "{}__{}".format(
                            party_id_str, description.pk
                        )
                    if not joint_text.search(description.description):
                        label = description.description
                        if not description.active:
                            label = f"{label} (inactive)"
                        names.append(
                            (
                                party_id_str,
                                {
                                    "label": label,
                                    "register": party.register or "all",
                                },
                            )
                        )
                party_names = (party.format_name, names)
            else:
                party_names = (
                    str(party.ec_id),
                    {
                        "label": party.format_name,
                        "register": party.register or "all",
                    },
                )

            result.append(party_names)
        return result

    def default_party_choices(
        self,
        register=None,
        extra_party_ids=None,
        only_active_descriptions=False,
        extra_description_ids=None,
    ):
        qs = self
        if register:
            qs = qs.register(register)
        return qs.party_choices(
            include_descriptions=True,
            include_non_current=False,
            exclude_deregistered=True,
            include_description_ids=True,
            extra_party_ids=extra_party_ids,
            only_active_descriptions=only_active_descriptions,
            extra_description_ids=extra_description_ids,
        )
