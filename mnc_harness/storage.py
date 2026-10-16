"""Local SQLite storage with versioned review and analysis transactions."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from typing import Callable, Iterator
from uuid import uuid4

from pydantic import ValidationError

from .contracts import Finding, Inspection, ReviewUpdate


class RevisionConflict(Exception):
    def __init__(self, expected_revision: int, actual_revision: int) -> None:
        self.expected_revision = expected_revision
        self.actual_revision = actual_revision
        super().__init__("The inspection changed. Reload it before saving.")


class WorkflowError(ValueError):
    """A requested transition would produce an inconsistent inspection."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Store:
    """Connections belong to a single operation and are always closed."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.images = self.root / "images"
        self.root.mkdir(parents=True, exist_ok=True)
        self.images.mkdir(exist_ok=True)
        self.db_path = self.root / "inspections.sqlite3"
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS inspections (
                    id TEXT PRIMARY KEY,
                    revision INTEGER NOT NULL CHECK (revision >= 1),
                    created_at TEXT NOT NULL,
                    image_filename TEXT NOT NULL UNIQUE,
                    document TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS inspection_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    inspection_id TEXT NOT NULL REFERENCES inspections(id),
                    revision INTEGER NOT NULL,
                    event TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    snapshot TEXT NOT NULL,
                    UNIQUE (inspection_id, revision)
                );
                """
            )

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA busy_timeout=10000")
            yield connection
        except BaseException:
            if connection.in_transaction:
                connection.rollback()
            raise
        finally:
            if connection.in_transaction:
                connection.rollback()
            connection.close()

    @staticmethod
    def _row(connection: sqlite3.Connection, inspection_id: str) -> sqlite3.Row:
        row = connection.execute(
            "SELECT * FROM inspections WHERE id = ?", (inspection_id,)
        ).fetchone()
        if row is None:
            raise KeyError(inspection_id)
        return row

    @staticmethod
    def _history_entry(connection: sqlite3.Connection, inspection: Inspection, event: str) -> None:
        connection.execute(
            """INSERT INTO inspection_history
               (inspection_id, revision, event, created_at, snapshot) VALUES (?, ?, ?, ?, ?)""",
            (
                inspection.id,
                inspection.revision,
                event,
                inspection.updated_at.isoformat(),
                inspection.model_dump_json(),
            ),
        )

    def create_inspection(
        self,
        metadata: dict,
        image_bytes: bytes,
        filename: str,
        image_width: int,
        image_height: int,
    ) -> Inspection:
        if not isinstance(image_bytes, bytes) or not image_bytes:
            raise WorkflowError("A nonempty image is required.")
        inspection_id = str(uuid4())
        display_name = re.split(r"[/\\]", filename)[-1].replace("\x00", "").strip()
        if not display_name:
            display_name = "inspection-image"
        # The API decodes, orients and normalizes uploads to PNG before storage.
        # Never derive a disk path or a media type from the supplied filename.
        stored_name = f"{inspection_id}.png"
        image_path = self.images / stored_name
        timestamp = _now()
        inspection = Inspection(
            id=inspection_id,
            part_number=metadata.get("part_number", ""),
            product_family=metadata.get("product_family", "unspecified"),
            material=metadata.get("material", "unspecified"),
            process=metadata.get("process", ""),
            operator=metadata.get("operator", ""),
            filename=display_name[:255],
            image_width=image_width,
            image_height=image_height,
            image_url=f"/api/inspections/{inspection_id}/image",
            created_at=timestamp,
            updated_at=timestamp,
            revision=1,
        )
        image_created = False
        try:
            with image_path.open("xb") as image_file:
                image_created = True
                image_file.write(image_bytes)
            with self._connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    """INSERT INTO inspections
                       (id, revision, created_at, image_filename, document) VALUES (?, ?, ?, ?, ?)""",
                    (
                        inspection.id,
                        inspection.revision,
                        timestamp.isoformat(),
                        stored_name,
                        inspection.model_dump_json(),
                    ),
                )
                self._history_entry(connection, inspection, "registered")
                connection.commit()
        except BaseException:
            if image_created:
                image_path.unlink(missing_ok=True)
            raise
        return inspection

    def list_inspections(self) -> list[Inspection]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT document FROM inspections ORDER BY created_at DESC, id DESC"
            ).fetchall()
        return [Inspection.model_validate_json(row["document"]) for row in rows]

    def get_inspection(self, inspection_id: str) -> Inspection:
        with self._connection() as connection:
            document = self._row(connection, inspection_id)["document"]
        return Inspection.model_validate_json(document)

    def _mutate(
        self,
        inspection_id: str,
        expected_revision: int,
        event: str,
        change: Callable[[Inspection], dict],
    ) -> Inspection:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = self._row(connection, inspection_id)
            current = Inspection.model_validate_json(row["document"])
            if current.revision != expected_revision:
                raise RevisionConflict(expected_revision, current.revision)
            document = current.model_dump(mode="json")
            document.update(change(current))
            document.update(revision=current.revision + 1, updated_at=_now())
            try:
                updated = Inspection.model_validate(document)
            except ValidationError as error:
                raise WorkflowError(str(error)) from error
            cursor = connection.execute(
                "UPDATE inspections SET revision = ?, document = ? WHERE id = ? AND revision = ?",
                (updated.revision, updated.model_dump_json(), inspection_id, expected_revision),
            )
            if cursor.rowcount != 1:
                raise RevisionConflict(expected_revision, self._row(connection, inspection_id)["revision"])
            self._history_entry(connection, updated, event)
            connection.commit()
        return updated

    def review(self, inspection_id: str, payload: ReviewUpdate, *, enricher: Callable | None = None) -> Inspection:
        # Revalidate instances as callers may have used model_copy without validation.
        payload = ReviewUpdate.model_validate(payload.model_dump(mode="json"))

        def apply(current: Inspection) -> dict:
            existing = {finding.id: finding for finding in current.findings}
            readonly_fields = (
                "origin", "confidence", "evidence", "cause_candidates", "recommended_actions"
            )
            reviewed_findings = []
            for finding in payload.findings:
                previous = existing.get(finding.id)
                if previous is None:
                    if (
                        finding.origin != "operator"
                        or finding.confidence is not None
                        or finding.evidence
                        or finding.cause_candidates
                        or finding.recommended_actions
                    ):
                        raise WorkflowError("Manual regions cannot introduce model provenance or claims.")
                elif any(
                    getattr(finding, field) != getattr(previous, field) for field in readonly_fields
                ):
                    raise WorkflowError("Review cannot modify model provenance or supported claims.")
                record = finding.model_dump(mode="json")
                if previous is not None and (
                    finding.box != previous.box or finding.defect_type != previous.defect_type
                ):
                    # A new location or classification is an operator observation.
                    # Evidence and calibration belong to the original model region.
                    record.update(
                        origin="operator", confidence=None, evidence=[],
                        cause_candidates=[], recommended_actions=[],
                    )
                if enricher is not None:
                    canonical = Finding.model_validate(record)
                    before = canonical.model_dump(mode="json")
                    supplied = enricher(canonical, current.model_copy(deep=True))
                    enriched = Finding.model_validate(supplied.model_dump(mode="json") if isinstance(supplied, Finding) else supplied)
                    after = enriched.model_dump(mode="json")
                    if any(after[key] != before[key] for key in
                           ("id", "box", "defect_type", "origin", "confidence", "observation")):
                        raise WorkflowError("Knowledge cannot modify an inspection observation.")
                    record = enriched.model_dump(mode="json")
                reviewed_findings.append(record)
            status = "reviewed" if payload.decision in {"ok", "ng"} else (
                "analyzed" if current.model_id is not None else "registered"
            )
            return {
                "findings": reviewed_findings,
                "status": status,
                "review_decision": payload.decision,
                "reviewer": payload.reviewer,
                "review_note": payload.note,
            }

        return self._mutate(inspection_id, payload.expected_revision, "review_updated", apply)

    def replace_analysis(
        self,
        inspection_id: str,
        expected_revision: int,
        findings: list[Finding],
        model_id: str,
        model_version: str,
    ) -> Inspection:
        return self._mutate(
            inspection_id,
            expected_revision,
            "analysis_replaced",
            lambda _: {
                "findings": [finding.model_dump(mode="json") for finding in findings],
                "model_id": model_id,
                "model_version": model_version,
                "status": "analyzed",
                "review_decision": "pending",
                "reviewer": None,
                "review_note": None,
            },
        )

    def image_path(self, inspection_id: str) -> Path:
        with self._connection() as connection:
            filename = self._row(connection, inspection_id)["image_filename"]
        image_path = (self.images / filename).resolve()
        if image_path.parent != self.images.resolve():
            raise WorkflowError("The stored image path is invalid.")
        if not image_path.is_file():
            raise FileNotFoundError("The inspection image is missing.")
        return image_path

    def history(self, inspection_id: str) -> list[dict]:
        with self._connection() as connection:
            self._row(connection, inspection_id)
            rows = connection.execute(
                """SELECT revision, event, created_at, snapshot FROM inspection_history
                   WHERE inspection_id = ? ORDER BY revision""",
                (inspection_id,),
            ).fetchall()
        return [
            {
                "revision": row["revision"],
                "event": row["event"],
                "created_at": row["created_at"],
                "snapshot": json.loads(row["snapshot"]),
            }
            for row in rows
        ]
