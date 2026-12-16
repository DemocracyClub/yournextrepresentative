from datetime import timedelta

import people.tests.factories
from candidates.models import LoggedAction
from candidates.models.db import ActionType
from django.utils import timezone
from django_webtest import WebTest

from .auth import TestUserMixin


class TestRecentChangesView(TestUserMixin, WebTest):
    def setUp(self):
        test_person_1 = people.tests.factories.PersonFactory.create(
            id=9876, name="Test Candidate for Recent Changes"
        )
        test_person_2 = people.tests.factories.PersonFactory.create(
            id=1234, name="Another Test Candidate for Recent Changes"
        )
        self.action1 = LoggedAction.objects.create(
            user=self.user,
            action_type=ActionType.PERSON_CREATE,
            ip_address="127.0.0.1",
            person=test_person_1,
            popit_person_new_version="1234567890abcdef",
            source="Just for tests...",
        )
        self.action2 = LoggedAction.objects.create(
            user=self.user,
            action_type=ActionType.CANDIDACY_DELETE,
            ip_address="127.0.0.1",
            person=test_person_2,
            popit_person_new_version="987654321",
            source="Also just for testing",
        )

    def tearDown(self):
        self.action2.delete()
        self.action1.delete()

    def test_recent_changes_page(self):
        # Just a smoke test to check that the page loads:
        response = self.app.get("/recent-changes")
        table = response.html.find("table")
        self.assertEqual(5, len(table.find_all("tr")))


class TestRecentChangesDateFilter(TestUserMixin, WebTest):
    def setUp(self):
        person = people.tests.factories.PersonFactory.create(
            id=4455, name="Nancy Wheeler"
        )
        old_action = LoggedAction.objects.create(
            user=self.user,
            action_type=ActionType.PERSON_CREATE,
            ip_address="127.0.0.1",
            person=person,
            popit_person_new_version="abc",
            source="old source",
        )
        LoggedAction.objects.filter(pk=old_action.pk).update(
            created=timezone.now() - timedelta(days=60)
        )
        LoggedAction.objects.create(
            user=self.user,
            action_type=ActionType.PERSON_CREATE,
            ip_address="127.0.0.1",
            person=person,
            popit_person_new_version="def",
            source="new source",
        )

    def test_defaults_to_last_month(self):
        response = self.app.get("/recent-changes")
        self.assertContains(response, "new source")
        self.assertNotContains(response, "old source")
        start_input = response.html.find("input", {"name": "start_date"})
        end_input = response.html.find("input", {"name": "end_date"})
        self.assertEqual(start_input["type"], "date")
        self.assertEqual(end_input["value"], timezone.localdate().isoformat())

    def test_explicit_date_range(self):
        today = timezone.localdate()
        start = (today - timedelta(days=90)).isoformat()
        end = (today - timedelta(days=30)).isoformat()
        response = self.app.get(
            f"/recent-changes?start_date={start}&end_date={end}"
        )
        self.assertContains(response, "old source")
        self.assertNotContains(response, "new source")

    def test_empty_dates_remove_limit(self):
        response = self.app.get("/recent-changes?start_date=&end_date=")
        self.assertContains(response, "old source")
        self.assertContains(response, "new source")

    def test_end_date_before_start_date_is_invalid(self):
        today = timezone.localdate()
        start = today.isoformat()
        end = (today - timedelta(days=5)).isoformat()
        response = self.app.get(
            f"/recent-changes?start_date={start}&end_date={end}"
        )
        self.assertContains(
            response, "End date can&#x27;t be before start date"
        )
        self.assertNotContains(response, "new source")
        self.assertNotContains(response, "old source")


class TestLoggedActionRecentChangesFilter(TestUserMixin, WebTest):
    def setUp(self):
        self.person = people.tests.factories.PersonFactory.create(
            id=2233, name="Joyce Byers"
        )

    def test_filters(self):
        response = self.app.get(
            "/person/{id}/update".format(id=self.person.id), user=self.user
        )
        form = response.forms["person-details"]
        form["name"] = "Joyce Myers"
        form["source"] = "www.google.com"
        response = form.submit()

        self.person.refresh_from_db()
        self.assertEqual(self.person.name, "Joyce Myers")
        version = self.person.versions[0]  # Latest version
        self.assertEqual(version["information_source"], "www.google.com")

        response = self.app.get(
            "/person/{id}/update".format(id=self.person.id), user=self.user
        )
        form["gender"] = "female"
        form["source"] = "www.twitter.com"
        form.submit()

        self.person.refresh_from_db()
        self.assertEqual(self.person.gender, "female")
        version = self.person.versions[0]
        self.assertEqual(version["information_source"], "www.twitter.com")

        self.assertEqual(2, len(self.person.versions))

        response = self.app.get("/recent-changes?version_fields=name")
        table = response.html.find("table")
        self.assertEqual(3, len(table.find_all("tr")))
        self.assertContains(response, "Person updated")
