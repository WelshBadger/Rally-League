"""Offline tests for the robots gate. No network needed."""
import os
import tempfile
import unittest
from unittest.mock import MagicMock

from scraper.fetcher import BlockedByRobots, Fetcher


def fake_response(status, text=""):
    r = MagicMock()
    r.status_code = status
    r.text = text
    return r


class RobotsGateTests(unittest.TestCase):
    def make(self, robots_status, robots_text=""):
        f = Fetcher(cache_dir=tempfile.mkdtemp())
        calls = []

        def fake_get(url, timeout=None):
            calls.append(url)
            if url.endswith("/robots.txt"):
                return fake_response(robots_status, robots_text)
            return fake_response(200, "<html>ok</html>")

        f.session.get = fake_get
        return f, calls

    def test_disallowed_site_is_never_fetched(self):
        f, calls = self.make(200, "User-agent: *\nDisallow: /")
        with self.assertRaises(BlockedByRobots):
            f.get("https://example.test/results/1")
        self.assertEqual(calls, ["https://example.test/robots.txt"])  # page never requested

    def test_forbidden_robots_fails_closed(self):
        f, _ = self.make(403)
        with self.assertRaises(BlockedByRobots):
            f.get("https://example.test/results/1")

    def test_allowed_site_is_fetched_and_cached(self):
        f, calls = self.make(200, "User-agent: *\nAllow: /")
        f.crawl_delay = lambda url: 0
        self.assertIn("ok", f.get("https://example.test/a"))
        f.get("https://example.test/a")  # second call served from cache
        self.assertEqual(calls.count("https://example.test/a"), 1)

    def test_no_robots_file_means_allowed(self):
        f, _ = self.make(404)
        f.crawl_delay = lambda url: 0
        self.assertIn("ok", f.get("https://example.test/a"))


if __name__ == "__main__":
    unittest.main()
