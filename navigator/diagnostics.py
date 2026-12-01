"""Server diagnostikasi (Render uchun foydali: xotira, ish vaqti)."""
from __future__ import annotations

import time

STARTED = time.time()


def _rss_mb() -> float:
    try:
        for line in open("/proc/self/status"):  # noqa: SIM115
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except Exception:  # noqa: BLE001
        pass
    try:
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    except Exception:  # noqa: BLE001
        return -1.0
