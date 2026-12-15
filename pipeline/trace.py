"""Logging and a simple per-stage trace.

Every log line carries the run id and stage. Each stage's timing, counts and
warnings go into the run report, so a run can be audited without reading code.
"""
import json
import logging
import time
from contextlib import contextmanager
from datetime import datetime, timezone


class _JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "run_id": getattr(record, "run_id", ""),
            "stage": getattr(record, "stage", ""),
            "msg": record.getMessage(),
        }, ensure_ascii=False)


class Run:
    def __init__(self, log_path=None, verbose=True):
        self.run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.report = {"run_id": self.run_id, "stages": {}, "warnings": []}
        self._log = logging.getLogger(f"momentum_map.{self.run_id}")
        self._log.setLevel(logging.INFO)
        self._log.propagate = False
        if verbose:
            h = logging.StreamHandler()
            h.setFormatter(logging.Formatter("%(levelname)-7s %(stage)-12s %(message)s"))
            self._log.addHandler(h)
        if log_path:
            fh = logging.FileHandler(log_path, encoding="utf-8")
            fh.setFormatter(_JsonFormatter())
            self._log.addHandler(fh)

    def log(self, stage, msg, *args, level=logging.INFO):
        self._log.log(level, msg, *args, extra={"run_id": self.run_id, "stage": stage})

    def warn(self, stage, msg):
        self.report["warnings"].append(f"[{stage}] {msg}")
        self.log(stage, msg, level=logging.WARNING)

    @contextmanager
    def stage(self, name):
        info = self.report["stages"].setdefault(name, {})
        t = time.perf_counter()
        self.log(name, "start")
        try:
            yield info
        except Exception as e:
            info["error"] = repr(e)
            self.log(name, "failed: %r", e, level=logging.ERROR)
            raise
        finally:
            info["seconds"] = round(time.perf_counter() - t, 3)
        self.log(name, "done in %ss %s", info["seconds"],
                 {k: v for k, v in info.items() if k != "seconds" and not isinstance(v, (list, dict))})
