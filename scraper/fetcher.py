"""Polite fetcher: checks robots.txt before every request, rate-limits per host, caches pages.

A source that disallows automated access is never fetched. There is deliberately no
override flag: if a site says no, the answer is to ask the site, not to bypass it.
"""
import hashlib
import os
import time
import urllib.robotparser
from urllib.parse import urlparse

import requests

from . import config


class BlockedByRobots(Exception):
    pass


class Fetcher:
    def __init__(self, cache_dir: str = config.CACHE_DIR):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = config.USER_AGENT
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._last_request: dict[str, float] = {}

    # ---- robots.txt ------------------------------------------------------
    def _robots_for(self, host_root: str):
        if host_root in self._robots:
            return self._robots[host_root]
        rp = urllib.robotparser.RobotFileParser()
        try:
            resp = self.session.get(host_root + "/robots.txt", timeout=config.REQUEST_TIMEOUT)
            if resp.status_code in (401, 403):
                # Access to robots.txt itself denied: treat the whole site as off limits.
                rp.disallow_all = True
            elif resp.status_code >= 400:
                rp.allow_all = True  # no robots.txt published
            else:
                rp.parse(resp.text.splitlines())
        except requests.RequestException:
            # Can't read robots.txt: fail closed, not open.
            rp.disallow_all = True
        self._robots[host_root] = rp
        return rp

    def allowed(self, url: str) -> bool:
        p = urlparse(url)
        root = f"{p.scheme}://{p.netloc}"
        return self._robots_for(root).can_fetch(config.USER_AGENT, url)

    def crawl_delay(self, url: str) -> float:
        p = urlparse(url)
        root = f"{p.scheme}://{p.netloc}"
        rp = self._robots_for(root)
        declared = rp.crawl_delay(config.USER_AGENT)
        return max(float(declared or 0), config.MIN_SECONDS_BETWEEN_REQUESTS)

    # ---- fetching --------------------------------------------------------
    def _cache_path(self, url: str) -> str:
        return os.path.join(self.cache_dir, hashlib.sha256(url.encode()).hexdigest() + ".html")

    def get(self, url: str, use_cache: bool = True, max_age_s: int = 7 * 86400) -> str:
        path = self._cache_path(url)
        if use_cache and os.path.exists(path) and time.time() - os.path.getmtime(path) < max_age_s:
            with open(path, encoding="utf-8") as fh:
                return fh.read()

        if not self.allowed(url):
            raise BlockedByRobots(url)

        host = urlparse(url).netloc
        wait = self.crawl_delay(url) - (time.time() - self._last_request.get(host, 0))
        if wait > 0:
            time.sleep(wait)

        resp = self.session.get(url, timeout=config.REQUEST_TIMEOUT)
        self._last_request[host] = time.time()
        if resp.status_code in (429, 503):
            # Back off hard and let the caller retry on the next run.
            raise RuntimeError(f"Rate limited by {host} ({resp.status_code}); stopping politely")
        resp.raise_for_status()

        with open(path, "w", encoding="utf-8") as fh:
            fh.write(resp.text)
        return resp.text
