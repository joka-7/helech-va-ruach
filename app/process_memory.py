"""How much memory the server process is using, read from Linux's /proc.

Render's dashboard graph is the usual place to look, but it lags and is not
reachable from scripts, so ``/api/health`` reports the same figure itself, to the operator
(app/operator_token.py).
"""

from __future__ import annotations

from pathlib import Path

STATUS_PATH = Path("/proc/self/status")
_KB_PER_MB = 1024


def parse_status(text: str) -> dict[str, int] | None:
    """Pick the resident and peak memory out of the text of ``/proc/<pid>/status``.

    Args:
        text: The file's contents.

    Returns:
        ``{"residentMb": ..., "peakMb": ...}``, or ``None`` if either figure is missing.
    """
    kilobytes: dict[str, int] = {}
    for line in text.splitlines():
        name, _, rest = line.partition(":")
        if name in ("VmRSS", "VmHWM"):
            parts = rest.split()
            if len(parts) == 2 and parts[1] == "kB" and parts[0].isdigit():
                kilobytes[name] = int(parts[0])
    if len(kilobytes) != 2:
        return None
    return {
        "residentMb": kilobytes["VmRSS"] // _KB_PER_MB,
        "peakMb": kilobytes["VmHWM"] // _KB_PER_MB,
    }


def current_memory(status_path: Path = STATUS_PATH) -> dict[str, int] | None:
    """The running process's memory, or ``None`` where ``/proc`` does not exist (not Linux)."""
    try:
        text = status_path.read_text(encoding="ascii", errors="replace")
    except OSError:
        return None
    return parse_status(text)
