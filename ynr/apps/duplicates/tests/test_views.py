import re
from unittest.mock import patch

from candidates.tests.auth import TestUserMixin
from candidates.tests.factories import (
    BallotPaperFactory,
    EarlierElectionFactory,
    ElectionFactory,
    MembershipFactory,
    PostFactory,
)
from django.test import TestCase
from django.urls import reverse
from duplicates.models import DuplicateSuggestion
from duplicates.views import DuplicateSuggestionListView
from parties.tests.factories import PartyFactory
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


class TestDuplicateSuggestionListFilters(TestUserMixin, TestCase):
    def setUp(self):
        self.url = reverse("duplicate-list")
        self.client.force_login(self.user_who_can_merge)

        post = PostFactory()
        current_ballot = BallotPaperFactory(
            election=ElectionFactory(), post=post
        )
        old_ballot = BallotPaperFactory(
            election=EarlierElectionFactory(), post=post
        )
        self.current_date = current_ballot.election.election_date
        self.old_date = old_ballot.election.election_date

        def suggest(ballot=None, other_ballot=None):
            people = []
            for b in (ballot, other_ballot):
                person = PersonFactory()
                if b:
                    MembershipFactory(
                        person=person, ballot=b, party=PartyFactory()
                    )
                people.append(person)
            return DuplicateSuggestion.objects.create(
                person=people[0], other_person=people[1], user=self.user
            )

        # Only the second person is in a current election
        self.current = suggest(old_ballot, current_ballot)
        self.old = suggest(old_ballot, old_ballot)
        self.none = suggest()

    def listed(self, **params):
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200)
        return set(response.context["object_list"])

    def test_no_filter(self):
        self.assertEqual(self.listed(), {self.current, self.old, self.none})

    def test_current_election(self):
        self.assertEqual(self.listed(current_election="True"), {self.current})
        self.assertEqual(
            self.listed(current_election="False"), {self.old, self.none}
        )

    def test_election_date(self):
        self.assertEqual(
            self.listed(election_date=self.current_date), {self.current}
        )
        self.assertEqual(
            self.listed(election_date=self.old_date), {self.current, self.old}
        )

    def test_sort(self):
        def ordered(**params):
            response = self.client.get(self.url, params)
            return list(response.context["object_list"])

        self.assertEqual(ordered(), [self.none, self.old, self.current])
        self.assertEqual(
            ordered(sort="newest"), [self.none, self.old, self.current]
        )
        self.assertEqual(
            ordered(sort="oldest"), [self.current, self.old, self.none]
        )

    def test_sort_respects_filters(self):
        response = self.client.get(
            self.url, {"sort": "oldest", "election_date": self.old_date}
        )
        self.assertEqual(
            list(response.context["object_list"]), [self.current, self.old]
        )

    def test_advanced_filters_open_only_when_filtered(self):
        for params, is_open in (
            ({}, False),
            ({"page": 1}, False),
            ({"sort": "oldest"}, True),
            ({"current_election": "True", "page": 1}, True),
        ):
            response = self.client.get(self.url, params)
            self.assertEqual(
                '<details open="">' in response.content.decode(),
                is_open,
                params,
            )

    def test_active_shortcut_ignores_page(self):
        def current_links(**params):
            html = self.client.get(self.url, params).content.decode()
            return re.findall(
                r'<a href="[^"]*" aria-current="true" >([^<]*)<', html
            )

        self.assertEqual(current_links(), ["All"])
        self.assertEqual(current_links(page=1), ["All"])
        self.assertEqual(
            current_links(current_election="True", page=1),
            ["In a current election"],
        )

    def test_default_sort_selected(self):
        for params, selected in (
            ({}, "newest"),
            ({"page": 1}, "newest"),
            ({"sort": "oldest"}, "oldest"),
        ):
            response = self.client.get(self.url, params)
            html = response.content.decode()
            self.assertEqual(
                html.count('aria-current="true" href="?sort='), 1, params
            )
            self.assertIn(
                f'<a aria-current="true" href="?sort={selected}">', html
            )

    def test_filters_preserved_in_pagination(self):
        with patch.object(DuplicateSuggestionListView, "paginate_by", 1):
            response = self.client.get(
                self.url, {"election_date": self.old_date}
            )
        self.assertContains(
            response, f"?election_date={self.old_date}&amp;page=2"
        )
