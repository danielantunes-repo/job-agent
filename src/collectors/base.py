import random
import time
from abc import ABC, abstractmethod

import httpx

from ..storage.db import insert_log
from ..storage.models import Job

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]


class BaseCollector(ABC):
    name: str = "base"
    max_retries: int = 3
    delay_min: float = 2.0
    delay_max: float = 5.0

    def collect(self) -> list[Job]:
        for attempt in range(1, self.max_retries + 1):
            try:
                jobs = self._fetch()
                insert_log("INFO", f"{self.name}.collect", f"Collected {len(jobs)} jobs")
                return jobs
            except Exception as exc:
                wait = 2 ** attempt
                insert_log("ERROR", f"{self.name}.collect.attempt_{attempt}", str(exc))
                if attempt < self.max_retries:
                    time.sleep(wait)
                else:
                    insert_log("ERROR", f"{self.name}.collect.failed", f"All {self.max_retries} attempts failed")
                    return []
        return []

    @abstractmethod
    def _fetch(self) -> list[Job]:
        ...

    def _random_delay(self) -> None:
        time.sleep(random.uniform(self.delay_min, self.delay_max))

    def _get_client(self) -> httpx.Client:
        return httpx.Client(
            headers={"User-Agent": random.choice(USER_AGENTS)},
            timeout=30,
            follow_redirects=True,
        )
