from datetime import datetime

import httpx

from ..storage.models import Job
from .base import BaseCollector


class RemoteOkCollector(BaseCollector):
    name = "remoteok"

    def __init__(self, tags: list[str], max_jobs: int = 10):
        self.tags = tags
        self.max_jobs = max_jobs

    def _fetch(self) -> list[Job]:
        # Remote.ok public JSON API — no auth required
        with httpx.Client(
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
            timeout=30,
        ) as client:
            response = client.get("https://remoteok.com/api")
            response.raise_for_status()
            data = response.json()

        # First item is a notice/metadata object, skip it
        listings = [item for item in data if isinstance(item, dict) and "position" in item]

        jobs: list[Job] = []
        for item in listings:
            if len(jobs) >= self.max_jobs:
                break

            tags_raw = item.get("tags", [])
            title_lower = item.get("position", "").lower()
            tags_lower = [t.lower() for t in tags_raw]

            # Filter by relevance to our tags
            if not any(t in tags_lower or t in title_lower for t in self.tags):
                continue

            url = item.get("url") or f"https://remoteok.com/remote-jobs/{item.get('id', '')}"

            jobs.append(Job(
                title=item.get("position", "Unknown"),
                company=item.get("company", "Unknown"),
                location="Remote",
                remote=True,
                description=item.get("description", "") or item.get("position", ""),
                stack_mentioned=tags_raw,
                source=self.name,
                url=url,
                collected_at=datetime.now(),
                contact_email=item.get("apply_url") if "@" in str(item.get("apply_url", "")) else None,
            ))
            self._random_delay()

        return jobs
