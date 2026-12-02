from django import forms
from django.contrib.postgres.aggregates import JSONBAgg
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.db.models.functions import JSONObject
from duplicates.models import DuplicateSuggestion
from elections.models import Election


class DuplicateSuggestionForm(forms.ModelForm):
    class Meta:
        model = DuplicateSuggestion
        fields = ["other_person", "suggestion_reason"]
        labels = {"suggestion_reason": "Reason"}
        widgets = {
            "other_person": forms.HiddenInput(),
            "suggestion_reason": forms.Textarea(
                attrs={
                    "placeholder": "Please explain why you think these two people are duplicates",
                    "rows": 3,
                    "required": "",
                }
            ),
        }
        error_messages = {
            "other_person": {
                "invalid_choice": "The other person ID provided was invalid",
                "required": "Other person ID was not provided",
            },
            "suggestion_reason": {
                "required": "Reason for suggesting duplicate was not provided"
            },
        }

    def __init__(self, *args, **kwargs):
        person = kwargs.pop("person")
        user = kwargs.pop("user")
        require_reason = kwargs.pop("require_reason", True)
        super().__init__(*args, **kwargs)
        self.instance.person = person
        self.instance.user = user
        # The model field allows blank for legacy data, but new
        # suggestions submitted via this form should always include a
        # reason. The initial GET request (used to check the other person
        # ID before the reason has been entered on the review page) opts
        # out of this by passing require_reason=False.
        self.fields["suggestion_reason"].required = require_reason

    def get_ballot_conflicts(self, person, other_person):
        ballot_conflicts = (
            Election.objects.filter(
                ballot__membership__person__in=(
                    person,
                    other_person,
                )
            )
            .values("slug")
            .annotate(
                ballots=JSONBAgg(
                    JSONObject(
                        ballot_paper_id="ballot__ballot_paper_id",
                        post_label="ballot__post__label",
                        person_id="ballot__membership__person_id",
                        person_name="ballot__membership__person__name",
                    ),
                    order_by="ballot__ballot_paper_id",
                ),
                n_ballots=Count("ballot", distinct=True),
            )
            .filter(n_ballots__gt=1)
        )
        errors = []

        if ballot_conflicts:
            errors = [
                "A candidate can't be on more than one ballot for the same organisation on the same day.",
                f"{self.instance.person} and {other_person} can't be suggested as duplicates because they are currently on different ballots in {[e['slug'] for e in ballot_conflicts]}:",
            ]
            for election in ballot_conflicts:
                candidacies = "; ".join(
                    f"{ballot['person_name']} ({ballot['person_id']}) is standing in "
                    f"{ballot['post_label']} ({ballot['ballot_paper_id']})"
                    for ballot in election["ballots"]
                )
                errors.append(f"{election['slug']}: {candidacies}")

        return ballot_conflicts, errors

    def clean(self):
        cleaned_data = super().clean()
        other_person = cleaned_data.get("other_person")

        if not other_person:
            return cleaned_data

        if self.instance.person.pk == other_person.pk:
            msg = f"You can't suggest a duplicate person ({self.instance.person.pk}) with themself ({other_person.pk})"
            self.add_error(field="other_person", error=msg)

        ballot_conflicts, ballot_conflicts_errors = self.get_ballot_conflicts(
            self.instance.person, other_person
        )
        if ballot_conflicts_errors:
            self.add_error(field="other_person", error=ballot_conflicts_errors)

        existing_suggestion = (
            DuplicateSuggestion.objects.for_both_people(
                person=self.instance.person, other_person=other_person
            )
            .open()
            .first()
        )
        if not existing_suggestion:
            return cleaned_data

        raise ValidationError(
            "A suggestion between these people is already open"
        )


class RejectionForm(forms.ModelForm):
    class Meta:
        model = DuplicateSuggestion
        fields = ["rejection_reasoning"]
        labels = {"rejection_reasoning": "Reason"}
        widgets = {
            "rejection_reasoning": forms.Textarea(
                attrs={
                    "placeholder": "Please explain your reasons for rejecting this suggestion"
                }
            )
        }

    def save(self, commit=True):
        """
        This is a rejection form so alwasy set status to NOT_DUPLICATE before
        saving
        """
        self.instance.status = DuplicateSuggestion.NOT_DUPLICATE
        return super().save(commit=commit)
