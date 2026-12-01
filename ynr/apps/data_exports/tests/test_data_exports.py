import csv
from urllib.parse import urlencode

from candidates.models import Ballot
from candidates.tests.uk_examples import UK2015ExamplesMixin
from data_exports.csv_fields import get_core_fieldnames
from data_exports.models import CSVDownloadLog, MaterializedMemberships
from data_exports.templatetags.data_field_value import data_cell
from data_exports.views import get_download_url
from django.core.management import call_command
from django.http import QueryDict
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from people.models import Person


def csv_to_dicts(csv_data):
    return csv.DictReader(csv_data.decode("utf-8").splitlines())


def csv_url(query_params):
    return f"{reverse('data_export')}?{urlencode(query_params)}"


class TestMaterializedMemberships(UK2015ExamplesMixin, TestCase):
    def test_materialized_view_populated(self):
        self.create_lots_of_candidates(
            self.earlier_election, ((self.labour_party, 16), (self.ld_party, 8))
        )
        self.assertEqual(MaterializedMemberships.objects.count(), 0)
        MaterializedMemberships.refresh_view()
        self.assertEqual(MaterializedMemberships.objects.count(), 24)

    def test_csv_simple_memberships(self):
        self.assertFalse(CSVDownloadLog.objects.exists())
        req = self.client.get(csv_url({}))
        csv_data = csv_to_dicts(req.getvalue())
        self.assertEqual(
            csv_data.fieldnames,
            get_core_fieldnames(),
        )
        self.assertEqual(CSVDownloadLog.objects.count(), 1)

    def test_filename_length_limited(self):
        req = self.client.get(csv_url({"ballot_paper_id": "a" * 300}))
        filename = req.headers["Content-Disposition"].split('"')[1]
        self.assertLessEqual(len(filename), 100)
        self.assertTrue(filename.startswith("dc-candidates-"))
        self.assertTrue(filename.endswith(".csv"))

    def test_extra_fields_show_in_export(self):
        req = self.client.get(csv_url({"extra_fields": "votes_cast"}))
        csv_data = csv_to_dicts(req.getvalue())
        self.assertTrue(
            "votes_cast" in csv_data.fieldnames,
        )

    def test_random_header_cant_be_added(self):
        req = self.client.get(csv_url({"extra_fields": "made_up"}))
        csv_data = csv_to_dicts(req.getvalue())
        self.assertFalse(
            "made_up" in csv_data.fieldnames,
        )

    def test_core_fields_row(self):
        self.create_lots_of_candidates(
            self.earlier_election, ((self.labour_party, 16), (self.ld_party, 8))
        )
        MaterializedMemberships.refresh_view()

        req = self.client.get(csv_url({}))
        csv_data = csv_to_dicts(req.getvalue())
        expected_person_id = Person.objects.all().first().pk
        self.assertDictEqual(
            next(csv_data),
            {
                "ballot_paper_id": "parl.14419.2010-05-06",
                "cancelled_poll": "f",
                "election_current": "f",
                "election_date": str(self.earlier_election.election_date),
                "election_id": "parl.2010-05-06",
                "party_id": "PP53",
                "party_name": "Labour Party",
                "person_id": f"{expected_person_id}",
                "person_name": f"John Doe {expected_person_id}",
                "post_label": "Member of Parliament for Edinburgh East",
                "seats_contested": "1",
            },
        )

    def test_data_export_frontend(self):
        self.create_lots_of_candidates(
            self.earlier_election, ((self.labour_party, 16), (self.ld_party, 8))
        )
        call_command("update_data_export_view")
        resp = self.client.get("/data/")
        self.assertEqual(resp.context["total_rows"], 24)
        self.assertEqual(len(resp.context["preview_rows"]), 24)
        self.assertContains(resp, "matched <strong>24</strong> rows")
        a_person = Person.objects.first()
        html_content = resp.content.decode("utf8")
        self.assertInHTML(
            f'<a href="/person/{a_person.pk}">{a_person.pk}</a>', html_content
        )

    def test_basic_filters(self):
        self.create_lots_of_candidates(
            self.earlier_election, ((self.labour_party, 16), (self.ld_party, 8))
        )
        call_command("update_data_export_view")
        ballot_paper_id = (
            Ballot.objects.exclude(membership=None).first().ballot_paper_id
        )
        resp = self.client.get("/data/")
        self.assertEqual(resp.context["total_rows"], 24)
        resp = self.client.get("/data/?ballot_paper_id=" + ballot_paper_id)
        self.assertEqual(resp.context["total_rows"], 6)
        self.assertEqual(len(resp.context["preview_rows"]), 6)

    def test_preview_limited_to_100_rows(self):
        self.create_lots_of_candidates(
            self.earlier_election,
            ((self.labour_party, 1100), (self.ld_party, 100)),
        )
        call_command("update_data_export_view")
        resp = self.client.get("/data/")
        self.assertEqual(resp.context["total_rows"], 1200)
        self.assertEqual(len(resp.context["preview_rows"]), 100)
        self.assertContains(resp, "matched <strong>1,200</strong> rows")
        self.assertContains(resp, "preview of the first 100")

    def test_data_call_template_tag(self):
        value = {"person_id": 12345, "party_name": None}
        self.assertEqual(
            data_cell("person_id", value), '<a href="/person/12345">12345</a>'
        )
        self.assertEqual(data_cell("party_name", value), "")

    def test_select_whole_group(self):
        self.create_lots_of_candidates(
            self.earlier_election, ((self.labour_party, 16), (self.ld_party, 8))
        )
        MaterializedMemberships.refresh_view()

        req = self.client.get(csv_url({}))
        csv_data = csv_to_dicts(req.getvalue())
        headers = list(next(csv_data).keys())
        self.assertListEqual(
            headers,
            [
                "person_id",
                "person_name",
                "election_id",
                "ballot_paper_id",
                "election_date",
                "election_current",
                "party_name",
                "party_id",
                "post_label",
                "cancelled_poll",
                "seats_contested",
            ],
        )

        req = self.client.get(csv_url({"field_group": "results"}))
        csv_data = csv_to_dicts(req.getvalue())
        headers = list(next(csv_data).keys())
        self.assertListEqual(
            headers,
            [
                "person_id",
                "person_name",
                "election_id",
                "ballot_paper_id",
                "election_date",
                "election_current",
                "party_name",
                "party_id",
                "post_label",
                "cancelled_poll",
                "seats_contested",
                "votes_cast",
                "elected",
                "tied_vote_winner",
                "rank",
                "turnout_reported",
                "spoilt_ballots",
                "total_electorate",
                "turnout_percentage",
                "results_source",
            ],
        )

    def test_complex_filter(self):
        self.create_lots_of_candidates(
            self.earlier_election, ((self.labour_party, 16), (self.ld_party, 8))
        )
        MaterializedMemberships.refresh_view()

        req = self.client.get(
            csv_url(
                {
                    # election_date=&ballot_paper_id=&election_id=parl&party_id=&cancelled=&
                    "format": "csv",
                    "field_group": "election",
                }
            )
        )
        csv_data = csv_to_dicts(req.getvalue())
        headers = list(next(csv_data).keys())
        self.assertListEqual(
            headers,
            [
                "person_id",
                "person_name",
                "election_id",
                "ballot_paper_id",
                "election_date",
                "election_current",
                "party_name",
                "party_id",
                "post_label",
                "cancelled_poll",
                "seats_contested",
                "by_election",
                "by_election_reason",
                "gss",
                "post_id",
                "candidates_locked",
                "nuts1",
                "organisation_name",
            ],
        )

    def test_last_updated_in_csv(self):
        self.create_lots_of_candidates(
            self.earlier_election, ((self.labour_party, 16), (self.ld_party, 8))
        )
        MaterializedMemberships.refresh_view()

        req = self.client.get(csv_url({"field_group": "person"}))
        csv_data = csv_to_dicts(req.getvalue())
        headers = list(next(csv_data).keys())
        self.maxDiff = None
        self.assertListEqual(
            headers,
            [
                "person_id",
                "person_name",
                "election_id",
                "ballot_paper_id",
                "election_date",
                "election_current",
                "party_name",
                "party_id",
                "post_label",
                "cancelled_poll",
                "seats_contested",
                "honorific_prefix",
                "honorific_suffix",
                "email",
                "facebook_page_url",
                "facebook_personal_url",
                "homepage_url",
                "blog_url",
                "linkedin_url",
                "party_ppc_page_url",
                "twitter_username",
                "mastodon_username",
                "wikipedia_url",
                "wikidata_id",
                "youtube_profile",
                "instagram_url",
                "blue_sky_url",
                "threads_url",
                "tiktok_url",
                "other_url",
                "mnis_id",
                "twfy_id",
                "gender",
                "birth_date",
                "death_date",
                "favourite_biscuit",
                "statement_to_voters",
                "statement_last_updated",
                "person_last_updated",
                "image",
            ],
        )


class TestGetDownloadURL(SimpleTestCase):
    def test_no_params(self):
        self.assertEqual(
            get_download_url(QueryDict("")), reverse("data_export") + "?"
        )

    def test_allowed_params_kept(self):
        url = get_download_url(
            QueryDict("election_id=parl.2024-07-04&party_id=PP52&format=csv")
        )
        self.assertEqual(
            url,
            f"{reverse('data_export')}?election_id=parl.2024-07-04&party_id=PP52&format=csv",
        )

    def test_unknown_params_removed(self):
        url = get_download_url(
            QueryDict(
                "election_id=parl.2024-07-04&email=a%40example.com&page=2"
            )
        )
        self.assertEqual(
            url, f"{reverse('data_export')}?election_id=parl.2024-07-04"
        )

    def test_multi_value_params_kept(self):
        url = get_download_url(QueryDict("party_id=PP52&party_id=PP53"))
        self.assertEqual(
            url, f"{reverse('data_export')}?party_id=PP52&party_id=PP53"
        )

    def test_extra_fields_multi_value_kept(self):
        url = get_download_url(
            QueryDict("extra_fields=email&extra_fields=image&page=2")
        )
        self.assertEqual(
            url,
            f"{reverse('data_export')}?extra_fields=email&extra_fields=image",
        )

    def test_filter_on_extra_field_kept(self):
        url = get_download_url(QueryDict("extra_fields=email&has_email=True"))
        self.assertEqual(
            url, f"{reverse('data_export')}?extra_fields=email&has_email=True"
        )

    def test_empty_params_stripped(self):
        url = get_download_url(QueryDict("election_id=&party_id=PP52"))
        self.assertEqual(url, f"{reverse('data_export')}?party_id=PP52")

    def test_original_query_params_not_mutated(self):
        query_params = QueryDict("election_id=parl.2024-07-04&page=2")
        get_download_url(query_params)
        self.assertEqual(query_params.get("page"), "2")
