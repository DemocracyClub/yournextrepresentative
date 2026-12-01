from django.test import TestCase
from parties.tests.factories import PartyFactory
from people.tests.factories import PersonFactory
from results.models import ResultEvent

BASE_URL = "https://moderngov.fareham.gov.uk/mgElectionAreaResults.aspx?ID=150&RPID=32599748"
TOKEN = "x" * 1000


class TestResultEventSourceCleaning(TestCase):
    def setUp(self):
        self.person = PersonFactory()
        self.party = PartyFactory()

    def save_event(self, source):
        event = ResultEvent.objects.create(
            winner=self.person,
            winner_party=self.party,
            old_post_id="foo",
            source=source,
        )
        event.refresh_from_db()
        return event

    def test_removes_afd_azwaf_tok(self):
        event = self.save_event(f"{BASE_URL}&afd_azwaf_tok={TOKEN}")
        self.assertEqual(event.source, BASE_URL)

    def test_removes_afd_azwaf_tok_from_middle_of_query(self):
        event = self.save_event(f"{BASE_URL}&afd_azwaf_tok={TOKEN}&foo=bar")
        self.assertEqual(event.source, f"{BASE_URL}&foo=bar")

    def test_non_url_source_left_alone(self):
        source = "Returning officer, afd_azwaf_tok=abc"
        self.assertEqual(self.save_event(source).source, source)

    def test_url_without_token_left_alone(self):
        self.assertEqual(self.save_event(BASE_URL).source, BASE_URL)
