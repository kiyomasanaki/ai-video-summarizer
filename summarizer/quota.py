"""Cost caps: a global daily summary quota and a maximum media duration.

The daily counter lives in a small JSON file (date + count) so it survives a
restart. Writes are atomic (temp file + rename) and guarded by a lock; the
server runs a single worker, so a process-local lock is enough.
"""

import json
import logging
import os
import tempfile
import threading
from datetime import date
from pathlib import Path
from typing import Callable, Optional, Tuple

logger = logging.getLogger(__name__)

DEFAULT_DAILY_LIMIT = 20
DEFAULT_MAX_DURATION_MIN = 90


class QuotaExceeded(Exception):
    code = "daily_limit"

    def __init__(self, message: str = "Limite du jour atteinte, réessaie demain."):
        super().__init__(message)


class MediaTooLong(Exception):
    code = "too_long"


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(0, int(raw))
    except ValueError:
        logger.warning("%s=%r is not an integer, using %d", name, raw, default)
        return default


def daily_limit() -> int:
    return _env_int("SUMMARIZER_DAILY_LIMIT", DEFAULT_DAILY_LIMIT)


def max_duration_min() -> int:
    return _env_int("SUMMARIZER_MAX_DURATION_MIN", DEFAULT_MAX_DURATION_MIN)


class DailyQuota:
    def __init__(
        self,
        path: Path,
        limit: Optional[int] = None,
        today: Callable[[], date] = date.today,
    ):
        self.path = Path(path)
        self._limit = limit
        self._today = today
        self._lock = threading.Lock()

    @property
    def limit(self) -> int:
        return daily_limit() if self._limit is None else self._limit

    def _read_count(self) -> int:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return 0
        if not isinstance(data, dict) or data.get("date") != self._today().isoformat():
            return 0
        try:
            return max(0, int(data.get("count", 0)))
        except (TypeError, ValueError):
            return 0

    def _write_count(self, count: int) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"date": self._today().isoformat(), "count": count})
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), prefix=".quota.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def remaining(self) -> Optional[int]:
        """Remaining summaries today, or None when unlimited."""
        limit = self.limit
        if limit == 0:
            return None
        with self._lock:
            return max(0, limit - self._read_count())

    def ensure_available(self) -> None:
        remaining = self.remaining()
        if remaining is not None and remaining <= 0:
            raise QuotaExceeded()

    def consume(self) -> None:
        """Atomically take one unit, raising QuotaExceeded when none is left."""
        limit = self.limit
        if limit == 0:
            return
        with self._lock:
            count = self._read_count()
            if count >= limit:
                raise QuotaExceeded()
            self._write_count(count + 1)


def _default_quota_path() -> Path:
    base = os.getenv("SUMMARIZER_QUOTA_FILE")
    if base:
        return Path(base)
    return Path.cwd() / "summaries" / ".quota.json"


_quota: Optional[DailyQuota] = None
_quota_lock = threading.Lock()


def get_quota() -> DailyQuota:
    global _quota
    with _quota_lock:
        if _quota is None:
            _quota = DailyQuota(_default_quota_path())
        return _quota


def set_quota(quota: Optional[DailyQuota]) -> None:
    """Replace the process quota (tests)."""
    global _quota
    with _quota_lock:
        _quota = quota


# ── Duration probing ─────────────────────────────────────────────────────────

def probe_url_info(url: str) -> Tuple[Optional[float], Optional[str]]:
    """(duration in seconds, title) from yt-dlp metadata; None when unknown."""
    try:
        import yt_dlp
    except ImportError:
        return None, None
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False, process=False)
    except Exception as exc:  # yt-dlp raises many types
        logger.info("Duration probe failed for URL: %s", exc)
        return None, None
    info = info or {}
    title = info.get("title") if isinstance(info.get("title"), str) else None
    try:
        duration = float(info["duration"]) if info.get("duration") is not None else None
    except (TypeError, ValueError):
        duration = None
    return duration, title


def probe_file_duration(path: str) -> Optional[float]:
    from summarizer.visual import probe_video

    return probe_video(path).get("duration")


def check_duration(seconds: Optional[float], limit_min: Optional[int] = None) -> None:
    """Raise MediaTooLong when the known duration exceeds the limit."""
    limit = max_duration_min() if limit_min is None else limit_min
    if seconds is None or limit <= 0:
        return
    if seconds > limit * 60:
        minutes = int(round(seconds / 60))
        raise MediaTooLong(
            f"Vidéo trop longue ({minutes} min). La limite est de {limit} min."
        )
