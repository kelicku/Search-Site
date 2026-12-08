"""Minimal RFC 9309 robots.txt parser.

Python's urllib.robotparser drops a trailing "?" from rules (so "Disallow: /company?" turns
into "Disallow: /company") and does not support "*" / "$" wildcards, which leads to wrong
answers in both directions. This implementation follows RFC 9309:

* the group whose user-agent token matches ours (case-insensitive) is used, else "*"
* multiple groups for the same agent are merged
* the longest matching rule wins; on a tie, Allow wins
* "*" matches any sequence, "$" anchors the end
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import quote, unquote, urlsplit


def _normalize_path(path: str) -> str:
    # Normalise percent-encoding so "/a%2Fb" and "/a/b" style differences compare consistently.
    return quote(unquote(path), safe="/?=&*$%:@!,;+~-._")


@dataclass
class _Rule:
    allow: bool
    path: str
    regex: re.Pattern

    @classmethod
    def build(cls, allow: bool, path: str) -> "_Rule":
        p = _normalize_path(path)
        anchored = p.endswith("$")
        body = p[:-1] if anchored else p
        rx = "".join(".*" if ch == "*" else re.escape(ch) for ch in body)
        return cls(allow, p, re.compile("^" + rx + ("$" if anchored else "")))


@dataclass
class RobotsTxt:
    groups: dict[str, list[_Rule]] = field(default_factory=dict)
    delays: dict[str, float] = field(default_factory=dict)

    @classmethod
    def parse(cls, text: str) -> "RobotsTxt":
        robots = cls()
        agents: list[str] = []
        in_rules = False
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, value = (x.strip() for x in line.split(":", 1))
            key = key.lower()
            if key == "user-agent":
                if in_rules:
                    agents, in_rules = [], False
                agents.append(value.lower())
                for a in agents:
                    robots.groups.setdefault(a, [])
            elif key in ("allow", "disallow"):
                in_rules = True
                if not agents:
                    continue
                if not value:
                    continue  # "Disallow:" (empty) = allow everything
                for a in agents:
                    robots.groups[a].append(_Rule.build(key == "allow", value))
            elif key == "crawl-delay":
                in_rules = True
                try:
                    d = float(value)
                except ValueError:
                    continue
                for a in agents:
                    robots.delays[a] = d
        return robots

    def _group_key(self, user_agent: str) -> str | None:
        token = re.split(r"[/\s]", user_agent.strip(), maxsplit=1)[0].lower()
        if token in self.groups:
            return token
        for name in self.groups:
            if name != "*" and name and name in token:
                return name
        return "*" if "*" in self.groups else None

    def can_fetch(self, user_agent: str, url: str) -> bool:
        key = self._group_key(user_agent)
        if key is None:
            return True
        parts = urlsplit(url)
        target = _normalize_path((parts.path or "/") + (f"?{parts.query}" if parts.query else ""))
        if target == "/robots.txt":
            return True
        best: _Rule | None = None
        for rule in self.groups.get(key, []):
            if rule.regex.match(target):
                if best is None or len(rule.path) > len(best.path) or (len(rule.path) == len(best.path) and rule.allow):
                    best = rule
        return True if best is None else best.allow

    def crawl_delay(self, user_agent: str) -> float | None:
        key = self._group_key(user_agent)
        return self.delays.get(key) if key else None
