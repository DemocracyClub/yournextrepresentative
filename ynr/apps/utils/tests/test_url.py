from django.test import SimpleTestCase
from utils.url import clean_url

UTM_PARAMS = ("utm_source", "utm_medium", "utm_campaign")


class TestCleanUrl(SimpleTestCase):
    def test_strips_all_utm_params(self):
        url = (
            "https://example.com/page?utm_source=a&utm_medium=b&utm_campaign=c"
        )
        self.assertEqual(clean_url(url, UTM_PARAMS), "https://example.com/page")

    def test_keeps_other_params(self):
        url = "https://example.com/page?id=1&utm_source=a&foo=bar&utm_medium=b&utm_campaign=c&baz=qux"
        self.assertEqual(
            clean_url(url, UTM_PARAMS),
            "https://example.com/page?id=1&foo=bar&baz=qux",
        )

    def test_preserves_fragment(self):
        url = "https://example.com/page?id=1&utm_source=a#section"
        self.assertEqual(
            clean_url(url, UTM_PARAMS), "https://example.com/page?id=1#section"
        )

    def test_url_without_matching_params_unchanged(self):
        url = "https://example.com/page?id=1&b=%20c"
        self.assertEqual(clean_url(url, UTM_PARAMS), url)

    def test_url_without_query_unchanged(self):
        url = "https://example.com/page"
        self.assertEqual(clean_url(url, UTM_PARAMS), url)

    def test_non_url_unchanged(self):
        value = "Not a url"
        self.assertEqual(clean_url(value, UTM_PARAMS), value)

    def test_invalid_url_unchanged(self):
        value = "http://[invalid/?utm_source=a"
        self.assertEqual(clean_url(value, UTM_PARAMS), value)
