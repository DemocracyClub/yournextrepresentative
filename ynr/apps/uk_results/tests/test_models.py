from candidates.tests.uk_examples import UK2015ExamplesMixin
from django.test import TestCase
from uk_results.models import ResultSet

BASE_URL = "https://moderngov.fareham.gov.uk/mgElectionAreaResults.aspx?ID=150&RPID=32599748"
TOKEN = "x" * 1000


class TestResultSetSourceCleaning(UK2015ExamplesMixin, TestCase):
    def save_result_set(self, source):
        result_set = ResultSet.objects.create(
            ballot=self.local_post.ballot_set.get(),
            source=source,
        )
        result_set.refresh_from_db()
        return result_set

    def test_removes_afd_azwaf_tok(self):
        result_set = self.save_result_set(f"{BASE_URL}&afd_azwaf_tok={TOKEN}")
        self.assertEqual(result_set.source, BASE_URL)

    def test_removes_afd_azwaf_tok_from_middle_of_query(self):
        result_set = self.save_result_set(
            f"{BASE_URL}&afd_azwaf_tok={TOKEN}&foo=bar"
        )
        self.assertEqual(result_set.source, f"{BASE_URL}&foo=bar")

    def test_non_url_source_left_alone(self):
        source = "Returning officer, afd_azwaf_tok=abc"
        self.assertEqual(self.save_result_set(source).source, source)

    def test_url_without_token_left_alone(self):
        self.assertEqual(self.save_result_set(BASE_URL).source, BASE_URL)
