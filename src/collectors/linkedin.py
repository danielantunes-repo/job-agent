from datetime import datetime

from bs4 import BeautifulSoup

from ..storage.models import Job
from .base import BaseCollector


class LinkedInCollector(BaseCollector):
    name = "linkedin"
    delay_min = 4.0
    delay_max = 8.0

    def __init__(self, search_params: list[str], location: str = "Brasil", max_jobs: int = 10):
        self.search_params = search_params
        self.location = location
        self.max_jobs = max_jobs

    def _fetch(self) -> list[Job]:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise RuntimeError("Playwright not installed. Run: pip install playwright && playwright install chromium")

        jobs: list[Job] = []
        seen_urls: set[str] = set()

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
            page = context.new_page()

            for query in self.search_params:
                if len(jobs) >= self.max_jobs:
                    break

                url = (
                    f"https://www.linkedin.com/jobs/search"
                    f"?keywords={query.replace(' ', '%20')}"
                    f"&location={self.location.replace(' ', '%20')}"
                    f"&f_E=1,2"  # Entry level + Associate
                )

                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=20000)
                    page.wait_for_timeout(3000)
                except Exception:
                    continue

                html = page.content()
                soup = BeautifulSoup(html, "html.parser")
                cards = soup.select("div.base-card") or soup.select("li.jobs-search-results__list-item")

                for card in cards:
                    if len(jobs) >= self.max_jobs:
                        break

                    link_tag = card.select_one("a.base-card__full-link") or card.select_one("a[href*='/jobs/view/']")
                    if not link_tag:
                        continue

                    job_url = link_tag.get("href", "").split("?")[0]
                    if not job_url or job_url in seen_urls:
                        continue
                    seen_urls.add(job_url)

                    title_tag = card.select_one("h3.base-search-card__title") or card.select_one("h3")
                    company_tag = card.select_one("h4.base-search-card__subtitle") or card.select_one("a.hidden-nested-link")
                    location_tag = card.select_one("span.job-search-card__location") or card.select_one("span[class*='location']")

                    title = title_tag.get_text(strip=True) if title_tag else "Unknown"
                    company = company_tag.get_text(strip=True) if company_tag else "Unknown"
                    location_text = location_tag.get_text(strip=True) if location_tag else ""

                    is_remote = any(w in location_text.lower() for w in ["remoto", "remote", "anywhere"])

                    jobs.append(Job(
                        title=title,
                        company=company,
                        location=location_text or None,
                        remote=is_remote,
                        description=f"{title} at {company}. Location: {location_text}",
                        stack_mentioned=[],
                        source=self.name,
                        url=job_url,
                        collected_at=datetime.now(),
                    ))

                self._random_delay()

            browser.close()

        return jobs
