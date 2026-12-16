from candidates.tests.auth import TestUserMixin
from django.test import TestCase
from django.urls import reverse
from duplicates.models import DuplicateSuggestion
from people.tests.factories import PersonFactory


class TestDuplicateSuggestionDetailView(TestUserMixin, TestCase):
    def setUp(self):
        self.person = PersonFactory()
        self.other_person = PersonFactory()
        self.suggestion = DuplicateSuggestion.objects.create(
            person=self.person,
            other_person=self.other_person,
            user=self.user,
            suggestion_reason="They look like the same person",
        )
        self.url = reverse(
            "duplicate-detail", kwargs={"pk": self.suggestion.pk}
        )

    def test_detail_matches_list_content(self):
        self.client.force_login(self.user_who_can_merge)
        detail = self.client.get(self.url)
        listing = self.client.get(reverse("duplicate-list"))
        self.assertEqual(detail.status_code, 200)
        for content in (
            "They look like the same person",
            self.person.name,
            self.other_person.name,
            self.suggestion.get_absolute_reject_url(),
            "Confirm duplicate",
        ):
            self.assertContains(detail, content)
            self.assertContains(listing, content)

    def test_requires_merge_permission(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_next_written_to_reject_form(self):
        self.client.force_login(self.user_who_can_merge)
        response = self.client.get(self.url, {"next": "/person/1/"})
        self.assertContains(
            response, '<input type="hidden" name="next" value="/person/1/">'
        )

    def test_no_next_field_without_next_param(self):
        self.client.force_login(self.user_who_can_merge)
        response = self.client.get(self.url)
        self.assertNotContains(response, 'name="next"')

    def test_reject_redirects_to_next(self):
        self.client.force_login(self.user_who_can_merge)
        response = self.client.post(
            self.suggestion.get_absolute_reject_url(),
            {"rejection_reasoning": "No", "next": "/person/1/"},
        )
        self.assertRedirects(
            response, "/person/1/", fetch_redirect_response=False
        )

    def test_reject_ignores_unsafe_next(self):
        self.client.force_login(self.user_who_can_merge)
        response = self.client.post(
            self.suggestion.get_absolute_reject_url(),
            {
                "rejection_reasoning": "No",
                "next": "https://really-bad-website.com/steal-all-your-data",
            },
        )
        self.assertRedirects(
            response, reverse("duplicate-list"), fetch_redirect_response=False
        )

    def test_reject_without_next_goes_to_list(self):
        self.client.force_login(self.user_who_can_merge)
        response = self.client.post(
            self.suggestion.get_absolute_reject_url(),
            {"rejection_reasoning": "No"},
        )
        self.assertRedirects(
            response, reverse("duplicate-list"), fetch_redirect_response=False
        )

    def test_rejected_suggestion_not_found(self):
        self.suggestion.status = DuplicateSuggestion.NOT_DUPLICATE
        self.suggestion.save()
        self.client.force_login(self.user_who_can_merge)
        self.assertEqual(self.client.get(self.url).status_code, 404)
