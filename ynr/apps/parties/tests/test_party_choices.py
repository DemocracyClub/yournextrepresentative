from candidates.tests.auth import TestUserMixin
from candidates.tests.uk_examples import UK2015ExamplesMixin
from django_webtest import WebTest
from parties.models import Party
from parties.tests.fixtures import DefaultPartyFixtures

from .factories import PartyDescriptionFactory


class TestPartyChoices(
    DefaultPartyFixtures, TestUserMixin, UK2015ExamplesMixin, WebTest
):
    maxDiff = None

    def test_hardly_any_candidates_at_all(self):
        party_choices = Party.objects.register("GB").party_choices()
        self.assertEqual(
            party_choices,
            [
                ("", ""),
                (
                    self.conservative_party.ec_id,
                    {"label": "Conservative Party", "register": "GB"},
                ),
                (
                    self.green_party.ec_id,
                    {"label": "Green Party", "register": "GB"},
                ),
                (
                    "Independent",
                    [
                        (
                            "ynmp-party:2",
                            {"label": "Independent", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[blank]", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[No party listed]", "register": "all"},
                        ),
                    ],
                ),
                (
                    self.labour_party.ec_id,
                    {"label": "Labour Party", "register": "GB"},
                ),
                (
                    self.ld_party.ec_id,
                    {"label": "Liberal Democrats", "register": "GB"},
                ),
                (
                    "ynmp-party:12522",
                    {"label": "Speaker seeking re-election", "register": "all"},
                ),
            ],
        )

    def test_only_candidates_in_earlier_election(self):
        self.create_lots_of_candidates(
            self.earlier_election, ((self.labour_party, 16), (self.ld_party, 8))
        )
        party_choices = Party.objects.register("GB").party_choices()
        self.assertEqual(
            party_choices,
            [
                ("", ""),
                (
                    self.labour_party.ec_id,
                    {"label": "Labour Party", "register": "GB"},
                ),
                (
                    self.ld_party.ec_id,
                    {"label": "Liberal Democrats", "register": "GB"},
                ),
                (
                    self.conservative_party.ec_id,
                    {"label": "Conservative Party", "register": "GB"},
                ),
                (
                    self.green_party.ec_id,
                    {"label": "Green Party", "register": "GB"},
                ),
                (
                    "Independent",
                    [
                        (
                            "ynmp-party:2",
                            {"label": "Independent", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[blank]", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[No party listed]", "register": "all"},
                        ),
                    ],
                ),
                (
                    "ynmp-party:12522",
                    {"label": "Speaker seeking re-election", "register": "all"},
                ),
            ],
        )

    def test_enough_candidates_in_current_election(self):
        self.create_lots_of_candidates(
            self.election, ((self.ld_party, 30), (self.green_party, 15))
        )

        party_choices = Party.objects.register("GB").party_choices()
        self.assertEqual(
            party_choices,
            [
                ("", ""),
                (
                    self.ld_party.ec_id,
                    {"label": "Liberal Democrats", "register": "GB"},
                ),
                (
                    self.green_party.ec_id,
                    {"label": "Green Party", "register": "GB"},
                ),
                (
                    self.conservative_party.ec_id,
                    {"label": "Conservative Party", "register": "GB"},
                ),
                (
                    "Independent",
                    [
                        (
                            "ynmp-party:2",
                            {"label": "Independent", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[blank]", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[No party listed]", "register": "all"},
                        ),
                    ],
                ),
                (
                    self.labour_party.ec_id,
                    {"label": "Labour Party", "register": "GB"},
                ),
                (
                    "ynmp-party:12522",
                    {"label": "Speaker seeking re-election", "register": "all"},
                ),
            ],
        )

    def test_other_names_in_party_choices(self):
        self.create_lots_of_candidates(
            self.election, ((self.ld_party, 30), (self.green_party, 15))
        )
        PartyDescriptionFactory(
            party=self.ld_party, description="Scottish Liberal Democrats"
        )
        party_choices = Party.objects.register("GB").party_choices()
        self.assertEqual(
            party_choices,
            [
                ("", ""),
                (
                    "Liberal Democrats",
                    [
                        (
                            "PP90",
                            {"label": "Liberal Democrats", "register": "GB"},
                        ),
                        (
                            "PP90",
                            {
                                "label": "Scottish Liberal Democrats",
                                "register": "GB",
                            },
                        ),
                    ],
                ),
                (
                    self.green_party.ec_id,
                    {"label": "Green Party", "register": "GB"},
                ),
                (
                    self.conservative_party.ec_id,
                    {"label": "Conservative Party", "register": "GB"},
                ),
                (
                    "Independent",
                    [
                        (
                            "ynmp-party:2",
                            {"label": "Independent", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[blank]", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[No party listed]", "register": "all"},
                        ),
                    ],
                ),
                (
                    self.labour_party.ec_id,
                    {"label": "Labour Party", "register": "GB"},
                ),
                (
                    "ynmp-party:12522",
                    {"label": "Speaker seeking re-election", "register": "all"},
                ),
            ],
        )

    def test_enough_candidates_in_current_election_with_past_election(self):
        self.create_lots_of_candidates(
            self.election, ((self.ld_party, 30), (self.green_party, 15))
        )
        self.create_lots_of_candidates(
            self.earlier_election,
            ((self.conservative_party, 30), (self.labour_party, 15)),
        )
        party_choices = Party.objects.register("GB").party_choices()
        self.assertEqual(
            party_choices,
            [
                ("", ""),
                (
                    self.conservative_party.ec_id,
                    {"label": "Conservative Party", "register": "GB"},
                ),
                (
                    self.ld_party.ec_id,
                    {"label": "Liberal Democrats", "register": "GB"},
                ),
                (
                    self.green_party.ec_id,
                    {"label": "Green Party", "register": "GB"},
                ),
                (
                    self.labour_party.ec_id,
                    {"label": "Labour Party", "register": "GB"},
                ),
                (
                    "Independent",
                    [
                        (
                            "ynmp-party:2",
                            {"label": "Independent", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[blank]", "register": "all"},
                        ),
                        (
                            "ynmp-party:2",
                            {"label": "[No party listed]", "register": "all"},
                        ),
                    ],
                ),
                (
                    "ynmp-party:12522",
                    {"label": "Speaker seeking re-election", "register": "all"},
                ),
            ],
        )

    def test_inactive_descriptions_excluded_when_flag_set(self):
        PartyDescriptionFactory(
            party=self.ld_party, description="Scottish Liberal Democrats"
        )
        PartyDescriptionFactory(
            party=self.ld_party,
            description="Liberal Democrat Focus Team",
            active=False,
        )
        party_choices = dict(
            Party.objects.register("GB").party_choices(
                only_active_descriptions=True
            )
        )
        self.assertEqual(
            party_choices["Liberal Democrats"],
            [
                ("PP90", {"label": "Liberal Democrats", "register": "GB"}),
                (
                    "PP90",
                    {"label": "Scottish Liberal Democrats", "register": "GB"},
                ),
            ],
        )

    def test_inactive_descriptions_included_by_default(self):
        PartyDescriptionFactory(
            party=self.ld_party,
            description="Liberal Democrat Focus Team",
            active=False,
        )
        party_choices = dict(Party.objects.register("GB").party_choices())
        self.assertEqual(
            party_choices["Liberal Democrats"],
            [
                ("PP90", {"label": "Liberal Democrats", "register": "GB"}),
                (
                    "PP90",
                    {
                        "label": "Liberal Democrat Focus Team (inactive)",
                        "register": "GB",
                    },
                ),
            ],
        )

    def test_party_with_only_inactive_descriptions_is_not_a_group(self):
        PartyDescriptionFactory(
            party=self.ld_party,
            description="Liberal Democrat Focus Team",
            active=False,
        )
        party_choices = dict(
            Party.objects.register("GB").party_choices(
                only_active_descriptions=True
            )
        )
        self.assertNotIn("Liberal Democrats", party_choices)
        self.assertEqual(
            party_choices[self.ld_party.ec_id],
            {"label": "Liberal Democrats", "register": "GB"},
        )

    def test_extra_party_is_always_included(self):
        # passes in an extra_party_ids list which includes a party with
        # no current candidates and no active descriptions.
        # Then assert that party still appears in the list as a non-group
        self.ld_party.current_candidates = (
            0  # Make sure there are no candidates
        )
        self.ld_party.save()
        PartyDescriptionFactory(
            party=self.ld_party,
            description="Liberal Democrat Focus Team",
            active=False,
        )
        party_choices = dict(
            Party.objects.register("GB").party_choices(
                include_non_current=False,  # excludes parties with no candidates
                extra_party_ids=[self.ld_party.ec_id],
                only_active_descriptions=True,
            )
        )
        self.assertNotIn("Liberal Democrats", party_choices)
        self.assertEqual(
            party_choices[self.ld_party.ec_id],
            {"label": "Liberal Democrats", "register": "GB"},
        )

    def test_inactive_description_kept_when_in_extra_description_ids(self):
        PartyDescriptionFactory(
            party=self.ld_party, description="Scottish Liberal Democrats"
        )
        set_description = PartyDescriptionFactory(
            party=self.ld_party,
            description="Liberal Democrat Focus Team",
            active=False,
        )
        PartyDescriptionFactory(
            party=self.ld_party,
            description="Liberal Democrats Winning Here",
            active=False,
        )
        party_choices = dict(
            Party.objects.register("GB").party_choices(
                only_active_descriptions=True,
                extra_description_ids=[set_description.pk],
            )
        )
        self.assertEqual(
            party_choices["Liberal Democrats"],
            [
                ("PP90", {"label": "Liberal Democrats", "register": "GB"}),
                (
                    "PP90",
                    {"label": "Scottish Liberal Democrats", "register": "GB"},
                ),
                (
                    "PP90",
                    {
                        "label": "Liberal Democrat Focus Team (inactive)",
                        "register": "GB",
                    },
                ),
            ],
        )

    def _create_active_and_inactive_descriptions(self):
        for party in (self.ld_party, self.labour_party, self.green_party):
            PartyDescriptionFactory(party=party, description="Active")
            PartyDescriptionFactory(
                party=party, description="Inactive", active=False
            )

    def test_active_descriptions_fetched_in_constant_number_of_queries(self):
        # One query for the parties and one for all of their descriptions,
        # however many parties have descriptions.
        self._create_active_and_inactive_descriptions()
        with self.assertNumQueries(2):
            Party.objects.register("GB").party_choices(
                only_active_descriptions=True
            )

    def test_all_descriptions_fetched_in_constant_number_of_queries(self):
        self._create_active_and_inactive_descriptions()
        with self.assertNumQueries(2):
            Party.objects.register("GB").party_choices()
