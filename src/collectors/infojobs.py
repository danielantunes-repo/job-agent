from datetime import datetime

from bs4 import BeautifulSoup

from ..storage.models import Job
from .base import BaseCollector


class InfoJobsCollector(BaseCollector):
    name = "infojobs"

    def __init__(self, search_params: list[str], max_jobs: int = 10):
        self.search_params = search_params
        self.max_jobs = max_jobs

    def _fetch(self) -> list[Job]:
        jobs: list[Job] = []
        seen_urls: set[str] = set()

        for query in self.search_params:
            if len(jobs) >= self.max_jobs:
                break

            params = f"?q={query.replace(' ', '+')}&cidade=&nivel=0"
            url = f"https://www.infojobs.com.br/empregos.aspx{params}"

            with self._get_client() as client:
                response = client.get(url)
                if response.status_code != 200:
                    continue

            soup = BeautifulSoup(response.text, "html.parser")
            cards = soup.select("li.ij-listItemVaga") or soup.select("div.vaga")

            for card in cards:
                if len(jobs) >= self.max_jobs:
                    break

                link_tag = card.select_one("a[href*='/vaga/']") or card.select_one("a.ij-jobTitle")
                if not link_tag:
                    continue

                href = link_tag.get("href", "")
                job_url = href if href.startswith("http") else f"https://www.infojobs.com.br{href}"
                if job_url in seen_urls:
                    continue
                seen_urls.add(job_url)

                title_tag = card.select_one("h2.ij-jobTitle") or link_tag
                company_tag = card.select_one("span.ij-company") or card.select_one(".company")
                location_tag = card.select_one("span.ij-location") or card.select_one(".location")
                desc_tag = card.select_one("p.ij-descricao") or card.select_one("p.description")

                title = title_tag.get_text(strip=True) if title_tag else "Unknown"
                company = company_tag.get_text(strip=True) if company_tag else "Unknown"
                location_text = location_tag.get_text(strip=True) if location_tag else ""
                description = desc_tag.get_text(strip=True) if desc_tag else title

                is_remote = any(w in location_text.lower() for w in ["remoto", "remote", "home office"])

                jobs.append(Job(
                    title=title,
                    company=company,
                    location=location_text or None,
                    remote=is_remote,
                    description=description,
                    stack_mentioned=[],
                    source=self.name,
                    url=job_url,
                    collected_at=datetime.now(),
                ))
                self._random_delay()

        return jobs
