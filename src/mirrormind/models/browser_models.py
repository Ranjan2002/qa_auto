"""Runtime data models produced by the Browser Engine's capture APIs.

These are pure, serializable value objects (Pydantic v2). They contain no I/O
and are safe to hand to any downstream module (explorer, comparator, ...).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from .config_models import ScreenshotFormat

SameSite = Literal["Strict", "Lax", "None"]
ConsoleMessageType = Literal[
    "log", "debug", "info", "error", "warning", "dir", "dirxml", "table",
    "trace", "clear", "startGroup", "startGroupCollapsed", "endGroup",
    "assert", "profile", "profileEnd", "count", "timeEnd", "pageerror",
]


class _Record(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Cookie(_Record):
    name: str
    value: str
    domain: str = ""
    path: str = "/"
    expires: float | None = None
    http_only: bool = False
    secure: bool = False
    same_site: SameSite | None = None

    @classmethod
    def from_playwright(cls, raw: dict[str, Any]) -> Self:
        return cls(
            name=raw.get("name", ""),
            value=raw.get("value", ""),
            domain=raw.get("domain", ""),
            path=raw.get("path", "/"),
            expires=raw.get("expires"),
            http_only=bool(raw.get("httpOnly", False)),
            secure=bool(raw.get("secure", False)),
            same_site=raw.get("sameSite"),
        )

    def to_playwright(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "value": self.value,
            "path": self.path,
            "httpOnly": self.http_only,
            "secure": self.secure,
        }
        if self.domain:
            data["domain"] = self.domain
        if self.expires is not None:
            data["expires"] = self.expires
        if self.same_site is not None:
            data["sameSite"] = self.same_site
        return data


class ConsoleMessageRecord(_Record):
    type: ConsoleMessageType
    text: str
    location: dict[str, Any] = Field(default_factory=dict)


class NetworkRequestRecord(_Record):
    url: str
    method: str
    resource_type: str
    headers: dict[str, str] = Field(default_factory=dict)
    post_data: str | None = None
    is_navigation: bool = False


class NetworkResponseRecord(_Record):
    url: str
    status: int
    status_text: str = ""
    headers: dict[str, str] = Field(default_factory=dict)
    body: str | None = None
    body_truncated: bool = False
    from_service_worker: bool = False


class NetworkExchange(BaseModel):
    """A request paired with its response (response is ``None`` until received)."""

    model_config = ConfigDict(extra="ignore")

    request: NetworkRequestRecord
    response: NetworkResponseRecord | None = None
    failure: str | None = None


class StorageSnapshot(_Record):
    origin: str
    items: dict[str, str] = Field(default_factory=dict)


class AccessibilitySnapshot(_Record):
    """A serialized accessibility tree.

    Depending on the active Playwright version one of two representations is
    populated: ``root`` holds the legacy nested-dict tree; ``aria`` holds the
    modern ARIA snapshot (YAML text). At least one is set when capture succeeds.
    """

    root: dict[str, Any] | None = None
    aria: str | None = None


class ScreenshotResult(BaseModel):
    """An in-memory screenshot with helpers to persist it."""

    model_config = ConfigDict(extra="ignore")

    data: bytes = Field(repr=False)
    format: ScreenshotFormat
    full_page: bool
    path: str | None = None

    @property
    def size_bytes(self) -> int:
        return len(self.data)

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        if target.parent != Path():
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self.data)
        return target


__all__ = [
    "AccessibilitySnapshot",
    "ConsoleMessageRecord",
    "ConsoleMessageType",
    "Cookie",
    "NetworkExchange",
    "NetworkRequestRecord",
    "NetworkResponseRecord",
    "SameSite",
    "ScreenshotResult",
    "StorageSnapshot",
]
