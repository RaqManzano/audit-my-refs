from __future__ import annotations

import os
import sys
from time import perf_counter
from typing import TextIO


def format_elapsed(seconds: float) -> str:
    return f"{seconds:.2f}s"


class ProgressLogger:
    def __init__(self, stream: TextIO | None = None) -> None:
        self.stream = stream or sys.stdout
        self.interactive = bool(getattr(self.stream, "isatty", lambda: False)())
        self.use_color = self.interactive and os.getenv("TERM", "") != "dumb"
        self._pending_message: str | None = None

    def start(self, message: str) -> float:
        if self.interactive:
            self.stream.write(message)
            self.stream.flush()
            self._pending_message = message
        else:
            self.stream.write(f"{message}\n")
            self.stream.flush()
        return perf_counter()

    def done(self, message: str, started_at: float, detail: str = "") -> None:
        status = self._style("✓ done", "green")
        suffix = f" ({format_elapsed(perf_counter() - started_at)}"
        if detail:
            suffix += f"; {detail}"
        suffix += ")"
        line = f"{message} {status}{suffix}"
        if self.interactive and self._pending_message == message:
            self.stream.write(f"\r\033[2K{line}\n")
            self.stream.flush()
            self._pending_message = None
        else:
            self.stream.write(f"{line}\n")
            self.stream.flush()

    def info(self, message: str, tone: str = "muted") -> None:
        prefix = {
            "info": self._style("•", "blue"),
            "warn": self._style("!", "yellow"),
            "error": self._style("x", "red"),
            "success": self._style("✓", "green"),
            "muted": "-",
        }.get(tone, "-")
        if self.interactive and self._pending_message:
            self.stream.write("\n")
            self._pending_message = None
        self.stream.write(f"{prefix} {message}\n")
        self.stream.flush()

    def _style(self, text: str, color: str) -> str:
        if not self.use_color:
            return text
        code = {
            "green": "32",
            "yellow": "33",
            "red": "31",
            "blue": "36",
            "dim": "2",
        }.get(color)
        if not code:
            return text
        return f"\033[{code}m{text}\033[0m"
