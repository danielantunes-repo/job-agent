from datetime import datetime

from bs4 import BeautifulSoup

from ..storage.models import Job
from .base import BaseCollector


class IndeedCollector(BaseCollector):
    name = "indeed"
    delay_min = 3.0
    delay_max = 6.0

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

                url = f"https://br.indeed.com/jobs?q={query.replace(' ', '+')}&l={self.location.replace(' ', '+')}"
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=20000)
                    page.wait_for_timeout(2000)
                except Exception:
                    continue

                html = page.content()
                soup = BeautifulSoup(html, "html.parser")
                cards = soup.select("div.job_seen_beacon") or soup.select("div[class*='jobCard']")

                for card in cards:
                    if len(jobs) >= self.max_jobs:
                        break

                    link_tag = card.select_one("a[id^='job_']") or card.select_one("a[href*='/rc/clk']")
                    if not link_tag:
                        continue

                    href = link_tag.get("href", "")
                    job_url = f"https://br.indeed.com{href}" if href.startswith("/") else href
                    if job_url in seen_urls:
                        continue
                    seen_urls.add(job_url)

                    title_tag = card.select_one("h2.jobTitle span") or card.select_one("h2")
                    company_tag = card.select_one("span[data-testid='company-name']") or card.select_one(".companyName")
                    location_tag = card.select_one("div[data-testid='text-location']") or card.select_one(".companyLocation")
                    snippet_tag = card.select_one("div.job-snippet") or card.select_one("ul")

                    title = title_tag.get_text(strip=True) if title_tag else "Unknown"
                    company = company_tag.get_text(strip=True) if company_tag else "Unknown"
                    location_text = location_tag.get_text(strip=True) if location_tag else ""
                    description = snippet_tag.get_text(" ", strip=True) if snippet_tag else title

                    is_remote = any(w in location_text.lower() for w in ["remoto", "remote", "home office"])

                    jobs.append(Job(
                        title=title,
                        company=company,
                        location=location_text or None,
                        remote=is_remote,
                        description=f"{title} - {company}. {description}",
                        stack_mentioned=[],
                        source=self.name,
                        url=job_url,
                        collected_at=datetime.now(),
                    ))

                self._random_delay()

            browser.close()

        return jobs
