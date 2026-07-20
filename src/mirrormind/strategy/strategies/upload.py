"""Strategy for file-upload inputs."""

from __future__ import annotations

from typing import Any, ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class UploadStrategy(BaseStrategy):
    name: ClassVar[str] = "upload"
    priority: ClassVar[int] = 90
    description: ClassVar[str] = "File-upload coverage: size, type, naming, cancellation"
    target_role: ClassVar[ElementRole | None] = ElementRole.INPUT

    def matches(self, context: StrategyContext) -> bool:
        return context.input_type == "file"

    def _upload(self, context: StrategyContext, name: str, category: str, spec: dict[str, Any],
                *, obs: ObservationType, success: str, failure: str) -> TestScenario:
        return scenario(
            context, name=name, category=category,
            actions=[Act.upload(context.selector, spec=spec)],
            expected=[expect(obs, critical=category in {"wrong_extension", "huge_file"}),
                      expect(ObservationType.NO_UNHANDLED_EXCEPTION)],
            success=[success], failure=[failure], tags=["upload"],
        )

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Empty upload (submit without file)", category="empty_upload",
                     actions=[Act.submit(target)],
                     expected=[expect(ObservationType.VALIDATION_MESSAGE, "Prompts for a file if required")],
                     tags=["upload"]),
            self._upload(context, "Huge file", "huge_file",
                         {"filename": "huge.bin", "size_bytes": 2 * 1024 ** 3, "mime": "application/octet-stream"},
                         obs=ObservationType.FILE_REJECTED, success="Oversized file is rejected with a clear message",
                         failure="Oversized file is accepted or the page hangs"),
            self._upload(context, "Wrong extension", "wrong_extension",
                         {"filename": "malware.exe", "size_bytes": 1024, "mime": "application/x-msdownload"},
                         obs=ObservationType.FILE_REJECTED, success="Disallowed type is rejected",
                         failure="Executable/disallowed type is accepted"),
            self._upload(context, "Unicode filename", "unicode_filename",
                         {"filename": "报告_naïve_😀.pdf", "size_bytes": 2048, "mime": "application/pdf"},
                         obs=ObservationType.FILE_ACCEPTED, success="Unicode filename handled correctly",
                         failure="Filename is corrupted or upload fails"),
            self._upload(context, "Very long filename", "long_filename",
                         {"filename": "a" * 300 + ".txt", "size_bytes": 128, "mime": "text/plain"},
                         obs=ObservationType.FILE_ACCEPTED, success="Long filename truncated/displayed without breaking layout",
                         failure="Layout breaks or upload errors on long name"),
            self._upload(context, "Zero-byte file", "zero_byte",
                         {"filename": "empty.txt", "size_bytes": 0, "mime": "text/plain"},
                         obs=ObservationType.FILE_REJECTED, success="Empty file handled explicitly",
                         failure="0-byte file silently accepted as valid"),
            scenario(context, name="Duplicate upload", category="duplicate_upload",
                     actions=[Act.upload(target, spec={"filename": "dup.txt", "size_bytes": 64, "mime": "text/plain"}),
                              Act.upload(target, spec={"filename": "dup.txt", "size_bytes": 64, "mime": "text/plain"})],
                     expected=[expect(ObservationType.FILE_ACCEPTED, "Duplicate handled per spec (dedup or allowed)")],
                     tags=["upload"]),
            scenario(context, name="Cancel upload", category="cancel_upload",
                     actions=[Act.upload(target, spec={"filename": "cancel.bin", "size_bytes": 10 ** 7, "cancel": True})],
                     expected=[expect(ObservationType.UPLOAD_CANCELLED, "Cancellation leaves a clean state")],
                     failure=["Cancelled upload leaves partial/broken state"], tags=["upload"]),
        ]


__all__ = ["UploadStrategy"]
