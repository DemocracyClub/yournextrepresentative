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

    def test_rejected_suggestion_not_found(self):
        self.suggestion.status = DuplicateSuggestion.NOT_DUPLICATE
        self.suggestion.save()
        self.client.force_login(self.user_who_can_merge)
        self.assertEqual(self.client.get(self.url).status_code, 404)
