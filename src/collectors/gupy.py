from datetime import datetime

from ..storage.models import Job
from .base import BaseCollector


class GupyCollector(BaseCollector):
    name = "gupy"

    def __init__(self, search_params: list[str], max_jobs: int = 10):
        self.search_params = search_params
        self.max_jobs = max_jobs

    def _fetch(self) -> list[Job]:
        jobs: list[Job] = []
        seen_urls: set[str] = set()

        for query in self.search_params:
            if len(jobs) >= self.max_jobs:
                break

            # Gupy public search API
            url = "https://portal.api.gupy.io/api/job"
            params = {
                "jobName": query,
                "limit": self.max_jobs,
                "offset": 0,
            }

            with self._get_client() as client:
                response = client.get(url, params=params)
                if response.status_code != 200:
                    continue

                data = response.json()

            listings = data.get("data", [])

            for item in listings:
                if len(jobs) >= self.max_jobs:
                    break

                job_url = item.get("jobUrl") or f"https://portal.gupy.io/job/{item.get('id', '')}"
                if job_url in seen_urls:
                    continue
                seen_urls.add(job_url)

                workplace = item.get("workplaceType", "")
                is_remote = workplace.lower() in ("remote", "remoto", "hybrid", "hibrido")
                location = item.get("city") or item.get("state") or workplace

                description_parts = [
                    item.get("name", ""),
                    item.get("description", ""),
                    " ".join(item.get("disabilities", [])),
                ]
                description = " ".join(p for p in description_parts if p).strip() or item.get("name", "")

                jobs.append(Job(
                    title=item.get("name", "Unknown"),
                    company=item.get("careerPageName", "Unknown"),
                    location=location or None,
                    remote=is_remote,
                    description=description,
                    stack_mentioned=[],
                    source=self.name,
                    url=job_url,
                    collected_at=datetime.now(),
                ))
                self._random_delay()

        return jobs
