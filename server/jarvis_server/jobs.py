"""Tâches de fond (analyses longues) : progression suivie dans le panel et interrogeable par Jarvis."""
from __future__ import annotations

import asyncio
import secrets
import time
from datetime import datetime
from typing import Any, Awaitable, Callable

from .db import db


class Job:
    def __init__(self, kind: str, title: str):
        self.id = secrets.token_hex(4)
        self.kind = kind
        self.title = title
        self.status = "en cours"
        self.progress = 0.0
        self.detail = "démarrage…"
        self.result = ""
        self.created = datetime.now().isoformat(timespec="seconds")
        self.finished: str | None = None
        self.started_at = time.time()
        self.task: asyncio.Task | None = None
        self._last_save = 0.0

    def update(self, progress: float | None = None, detail: str | None = None) -> None:
        if progress is not None:
            self.progress = max(0.0, min(1.0, progress))
        if detail is not None:
            self.detail = detail
        if time.time() - self._last_save > 2:          # persistance limitée (pas à chaque e-mail)
            self._last_save = time.time()
            db.job_save(self.to_dict())

    def eta(self) -> str:
        if self.progress <= 0.02 or self.status != "en cours":
            return ""
        remaining = (time.time() - self.started_at) * (1 - self.progress) / self.progress
        return f"{int(remaining // 60)} min {int(remaining % 60)} s" if remaining >= 60 else f"{int(remaining)} s"

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "title": self.title, "status": self.status,
                "progress": round(self.progress, 4), "detail": self.detail, "result": self.result,
                "created": self.created, "finished": self.finished, "eta": self.eta()}


class JobManager:
    def __init__(self):
        self.running: dict[str, Job] = {}

    def start(self, kind: str, title: str, work: Callable[[Job], Awaitable[str]]) -> Job:
        job = Job(kind, title)
        self.running[job.id] = job
        db.job_save(job.to_dict())
        db.log("jobs", f"Tâche lancée : {title} ({job.id})")

        async def runner():
            try:
                job.result = await work(job)
                job.status, job.progress, job.detail = "terminée", 1.0, "terminée"
            except asyncio.CancelledError:
                job.status, job.detail = "annulée", "annulée"
            except Exception as e:
                job.status, job.detail, job.result = "erreur", str(e)[:500], f"Erreur : {e}"
                db.log("jobs", f"Tâche {job.id} en erreur : {e}", "error")
            job.finished = datetime.now().isoformat(timespec="seconds")
            db.job_save(job.to_dict())
            db.log("jobs", f"Tâche {job.status} : {title} ({job.id})")
            self.running.pop(job.id, None)

        job.task = asyncio.create_task(runner())
        return job

    async def wait(self, job: Job, seconds: float) -> bool:
        """Attend la fin de la tâche au plus `seconds` secondes (réponse immédiate si c'est rapide)."""
        if not job.task:
            return True
        done, _ = await asyncio.wait({job.task}, timeout=seconds)
        return bool(done)

    def get(self, job_id: str) -> dict[str, Any] | None:
        if job_id in self.running:
            return self.running[job_id].to_dict()
        return db.job(job_id)

    def list(self, limit: int = 20) -> list[dict[str, Any]]:
        live = {j.id: j.to_dict() for j in self.running.values()}
        rows = [live.get(r["id"], r) for r in db.jobs(limit)]
        return rows

    def cancel(self, job_id: str) -> bool:
        job = self.running.get(job_id)
        if job and job.task:
            job.task.cancel()
            return True
        return False


jobs = JobManager()
