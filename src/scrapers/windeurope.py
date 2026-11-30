"""WindEurope's dated news links, excluding navigation and promotional sections."""
from datetime import datetime
import re
from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from .industry_press import DatedIndustryListingScraper


class WindEuropeScraper(DatedIndustryListingScraper):
    def discover_article_urls(self, limit):
        self.listing_candidate_dates = {}
        self.listing_candidate_titles = {}
        page = self.client.get(self.source.url, allow_non_html=False)
        if not page:
            self._listing_failure = self.client.last_failure_reason or "listing fetch failed"
            return []
        for link in BeautifulSoup(page.text, "html.parser").select("a[href]"):
            url = urlsplit(urljoin(page.url, link["href"]))
            if (url.scheme, url.netloc) != ("https", "windeurope.org") or not re.fullmatch(r"/news/[\w-]+/?", url.path):
                continue
            label = link.get_text(" ", strip=True)
            match = re.match(r"^(\d{1,2}\s+[A-Za-z]+\s+20\d{2})\s+(.+)$", " ".join(label.split()))
            if not match:
                continue
            try:
                day = datetime.strptime(match[1], "%d %B %Y").date()
            except ValueError:
                continue
            key = urlunsplit((url.scheme, url.netloc, url.path.rstrip("/") + "/", "", ""))
            self.listing_candidate_dates[key] = day
            self.listing_candidate_titles[key] = match[2]
            if len(self.listing_candidate_dates) >= limit:
                break
        if not self.listing_candidate_dates:
            self._listing_failure = "no dated WindEurope news links"
        return list(self.listing_candidate_dates)
