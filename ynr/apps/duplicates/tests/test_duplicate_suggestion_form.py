from candidates.tests.auth import TestUserMixin
from candidates.tests.factories import MembershipFactory, PostFactory
from candidates.tests.uk_examples import UK2015ExamplesMixin
from django.test import TestCase
from duplicates.forms import DuplicateSuggestionForm
from people.tests.factories import PersonFactory


class TestDuplicateSuggestionFormBallotConflicts(
    TestUserMixin, UK2015ExamplesMixin, TestCase
):
    """
    A person can't stand on more than one ballot in the same election
    (e.g. in two wards of one council on the same day), so two people on
    different ballots in one election can't be the same person.
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # cls.local_ballot is Shepway South Ward in local.maidstone.2016-05-05.
        # Add a second ward to the same election.
        cls.other_local_post = PostFactory.create(
            elections=(cls.local_election,),
            slug="other-local",
            label="Other Local Ward",
            party_set=cls.gb_parties,
            organization=cls.local_council,
        )
        cls.other_local_ballot = cls.other_local_post.ballot_set.get()

    def setUp(self):
        super().setUp()
        self.person = PersonFactory(name="Alice Ward")
        self.other_person = PersonFactory(name="Alicia Ward")

    def stand(self, person, ballot):
        MembershipFactory(
            person=person,
            post=ballot.post,
            ballot=ballot,
            party=self.green_party,
        )

    def make_form(self):
        return DuplicateSuggestionForm(
            data={
                "other_person": self.other_person.pk,
                "suggestion_reason": "Similar names",
            },
            person=self.person,
            user=self.user,
        )

    def test_different_ballots_in_same_election_is_invalid(self):
        self.stand(self.person, self.local_ballot)
        self.stand(self.other_person, self.other_local_ballot)

        form = self.make_form()

        self.assertFalse(form.is_valid())
        errors = " ".join(form.errors["other_person"])
        self.assertIn("Alice Ward", errors)
        self.assertIn("Alicia Ward", errors)
        self.assertIn("Shepway South Ward", errors)
        self.assertIn("Other Local Ward", errors)
        self.assertIn(self.local_election.slug, errors)

    def test_same_ballot_is_valid(self):
        """
        The same person added twice to one ballot is the most common kind
        of duplicate, and PersonMerger can merge it.
        """
        self.stand(self.person, self.local_ballot)
        self.stand(self.other_person, self.local_ballot)

        form = self.make_form()

        self.assertTrue(form.is_valid(), form.errors)

    def test_same_organisation_on_different_days_is_valid(self):
        # Both are Commons ballots, one in self.election and one in
        # self.earlier_election.
        self.stand(self.person, self.dulwich_post_ballot)
        self.stand(self.other_person, self.camberwell_post_ballot_earlier)

        form = self.make_form()

        self.assertTrue(form.is_valid(), form.errors)

    def test_other_candidates_in_the_election_are_ignored(self):
        """
        Only the two people's own ballots should be counted, not every
        ballot in the election.
        """
        self.stand(self.person, self.local_ballot)
        self.stand(PersonFactory(), self.other_local_ballot)

        form = self.make_form()

        self.assertTrue(form.is_valid(), form.errors)

    def test_neither_person_standing_is_valid(self):
        form = self.make_form()

        self.assertTrue(form.is_valid(), form.errors)

    def test_every_conflicting_election_is_listed(self):
        self.stand(self.person, self.dulwich_post_ballot)
        self.stand(self.person, self.dulwich_post_ballot_earlier)
        self.stand(self.other_person, self.camberwell_post_ballot)
        self.stand(self.other_person, self.camberwell_post_ballot_earlier)

        form = self.make_form()

        self.assertFalse(form.is_valid())
        errors = " ".join(form.errors["other_person"])
        self.assertIn(self.election.slug, errors)
        self.assertIn(self.earlier_election.slug, errors)
