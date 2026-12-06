"""In-memory background jobs for the web UI.

Jobs live in the memory of a single process: the server must run with ONE
uvicorn worker, and jobs still running are lost when the server restarts.
"""

import threading
import time
import traceback
import uuid
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

MAX_CONCURRENT_JOBS = 2
FINISHED_JOB_TTL_SECONDS = 3600


class JobError(Exception):
    """An expected failure with a stable machine readable code for the UI."""

    def __init__(self, message: str, code: str = "error"):
        super().__init__(message)
        self.code = code


class Job:
    def __init__(self, source_label: str, style: str):
        self.id = uuid.uuid4().hex
        self.source_label = source_label
        self.style = style
        self.created_at = datetime.now().isoformat(timespec="seconds")
        self.status = "queued"
        self.logs: List[Dict[str, Any]] = []
        self.result: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None
        self.error_code: Optional[str] = None
        self.finished_at: Optional[float] = None
        self._cond = threading.Condition()

    # Called from the worker thread.
    def add_log(self, message: str, status: str = "INFO") -> None:
        with self._cond:
            self.logs.append({"message": str(message), "status": status, "ts": time.time()})
            self._cond.notify_all()

    def set_status(self, status: str) -> None:
        with self._cond:
            self.status = status
            self._cond.notify_all()

    def finish(self, result: Optional[Dict[str, Any]] = None, error: Optional[str] = None, code: Optional[str] = None) -> None:
        with self._cond:
            self.result = result
            self.error = error
            self.error_code = code
            self.status = "error" if error is not None else "done"
            self.finished_at = time.time()
            self._cond.notify_all()

    @property
    def finished(self) -> bool:
        return self.status in ("done", "error")

    def wait_for_change(self, log_count: int, status: str, timeout: float) -> None:
        """Block until new logs arrive, the status changes, or timeout."""
        with self._cond:
            self._cond.wait_for(
                lambda: len(self.logs) > log_count or self.status != status,
                timeout=timeout,
            )

    def snapshot(self) -> Dict[str, Any]:
        with self._cond:
            return {
                "id": self.id,
                "status": self.status,
                "source_label": self.source_label,
                "style": self.style,
                "created_at": self.created_at,
                "logs": list(self.logs),
                "result": self.result,
                "error": self.error,
                "error_code": self.error_code,
            }


class JobManager:
    def __init__(self, max_concurrent: int = MAX_CONCURRENT_JOBS):
        self._jobs: Dict[str, Job] = {}
        self._lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(max_concurrent)

    def get(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def _prune(self) -> None:
        now = time.time()
        for job_id in [
            jid for jid, job in self._jobs.items()
            if job.finished_at and now - job.finished_at > FINISHED_JOB_TTL_SECONDS
        ]:
            self._jobs.pop(job_id, None)

    def submit(
        self,
        job: Job,
        runner: Callable[[Job], Dict[str, Any]],
        cleanup: Optional[Callable[[], None]] = None,
    ) -> Job:
        with self._lock:
            self._prune()
            self._jobs[job.id] = job

        def _run() -> None:
            try:
                with self._slots:
                    job.set_status("running")
                    try:
                        result = runner(job)
                    except JobError as exc:
                        job.add_log(str(exc), "ERROR")
                        job.finish(error=str(exc), code=exc.code)
                    except Exception as exc:  # engine errors
                        traceback.print_exc()
                        job.add_log(str(exc) or exc.__class__.__name__, "ERROR")
                        job.finish(error=str(exc) or "Erreur inattendue.", code="error")
                    else:
                        job.finish(result=result)
            finally:
                if cleanup:
                    try:
                        cleanup()
                    except Exception:
                        traceback.print_exc()

        threading.Thread(target=_run, name=f"job-{job.id[:8]}", daemon=True).start()
        return job
