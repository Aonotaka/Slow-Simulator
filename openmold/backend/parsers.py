from __future__ import annotations

import re
from dataclasses import dataclass


PRESSURE_RE = re.compile(r"(?:p|pressure)\s*[=:]\s*([\d.eE+-]+)")
TIME_RE = re.compile(r"Time\s*=\s*([\d.eE+-]+)")
FILL_RE = re.compile(r"(?:fill|filled|alpha\.plastic(?:_outlet)?)\s*[=:]\s*([\d.eE+-]+)")
CONTINUITY_RE = re.compile(r"continuity\s+error\s*[=:]\s*([\d.eE+-]+)", re.IGNORECASE)


@dataclass
class ParsedLogFrame:
    sim_time: float | None = None
    pressure: float | None = None
    fill_ratio: float | None = None
    continuity_error: float | None = None


class LogParser:
    def parse(self, line: str) -> ParsedLogFrame:
        frame = ParsedLogFrame()

        time_match = TIME_RE.search(line)
        if time_match:
            frame.sim_time = float(time_match.group(1))

        pressure_match = PRESSURE_RE.search(line)
        if pressure_match:
            frame.pressure = float(pressure_match.group(1))

        fill_match = FILL_RE.search(line)
        if fill_match:
            frame.fill_ratio = float(fill_match.group(1))

        continuity_match = CONTINUITY_RE.search(line)
        if continuity_match:
            frame.continuity_error = float(continuity_match.group(1))

        return frame
