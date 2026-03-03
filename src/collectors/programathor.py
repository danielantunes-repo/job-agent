import re
from datetime import datetime

from bs4 import BeautifulSoup

from ..storage.models import Job
from .base import BaseCollector


class ProgramathorCollector(BaseCollector):
    name = "programathor"

    def __init__(self, search_params: list[str], max_jobs: int = 10):
        self.search_params = search_params
        self.max_jobs = max_jobs

    def _fetch(self) -> list[Job]:
        jobs: list[Job] = []
        seen_urls: set[str] = set()

        for query in self.search_params:
            if len(jobs) >= self.max_jobs:
                break

            url = f"https://programathor.com.br/jobs-{query.replace(' ', '-').lower()}"
            with self._get_client() as client:
                response = client.get(url)
                if response.status_code != 200:
                    continue

            soup = BeautifulSoup(response.text, "html.parser")
            cards = soup.select("div.cell-list")

            for card in cards:
                if len(jobs) >= self.max_jobs:
                    break

                link_tag = card.select_one("a[href*='/jobs/']")
                if not link_tag:
                    continue

                job_url = "https://programathor.com.br" + link_tag.get("href", "")
                if job_url in seen_urls:
                    continue
                seen_urls.add(job_url)

                title_tag = card.select_one("h3") or card.select_one("h2")
                company_tag = card.select_one(".company-name") or card.select_one("span.text-xsm")
                location_tag = card.select_one(".location") or card.select_one("span[class*='location']")
                tag_tags = card.select("span.tag") or card.select("span.badge")

                title = title_tag.get_text(strip=True) if title_tag else "Unknown"
                company = company_tag.get_text(strip=True) if company_tag else "Unknown"
                location_text = location_tag.get_text(strip=True) if location_tag else ""
                stack = [t.get_text(strip=True) for t in tag_tags if t.get_text(strip=True)]

                is_remote = any(w in location_text.lower() for w in ["remoto", "remote", "anywhere"])

                description_parts = [title]
                description_block = card.select_one("p") or card.select_one("div.description")
                if description_block:
                    description_parts.append(description_block.get_text(strip=True))
                description_parts.extend(stack)

                jobs.append(Job(
                    title=title,
                    company=company,
                    location=location_text or None,
                    remote=is_remote,
                    description=" | ".join(description_parts),
                    stack_mentioned=stack,
                    source=self.name,
                    url=job_url,
                    collected_at=datetime.now(),
                ))
                self._random_delay()

        return jobs
