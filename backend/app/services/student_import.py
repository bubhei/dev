"""Bulk CSV student import.

Validates and dedupes in Python (preloading existing admission numbers and
class/stream names) so a single bad row never poisons the transaction. Returns
a per-row result. For very large files this should move to an async Celery job
(PRD §3.3) — the shape here is designed to lift into a worker unchanged.

Expected CSV headers (case-insensitive): admission_number, full_name, gender,
nemis_number, class, stream, status. Only admission_number and full_name are
required.
"""

import csv
import io
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.academics import SchoolClass, Stream
from app.models.consent import Consent
from app.models.student import Gender, Student, StudentStatus
from app.schemas.student import ImportResult, ImportRowError

_REQUIRED = ("admission_number", "full_name")


async def import_students_csv(
    db: AsyncSession, content: str, *, school_id: uuid.UUID
) -> ImportResult:
    created = 0
    skipped = 0
    errors: list[ImportRowError] = []

    # Preload for fast, DB-error-free validation (all RLS-scoped to this school).
    existing_adm = set(
        (
            await db.scalars(select(Student.admission_number).where(Student.deleted_at.is_(None)))
        ).all()
    )
    classes = {
        c.name.lower(): c.id
        for c in (
            await db.scalars(select(SchoolClass).where(SchoolClass.deleted_at.is_(None)))
        ).all()
    }
    streams = {
        (s.class_id, s.name.lower()): s.id
        for s in (await db.scalars(select(Stream).where(Stream.deleted_at.is_(None)))).all()
    }

    reader = csv.DictReader(io.StringIO(content))
    if reader.fieldnames is None:
        return ImportResult(
            created=0, skipped=0, errors=[ImportRowError(row=0, message="empty file")]
        )
    normalized_fields = {(f or "").strip().lower() for f in reader.fieldnames}
    missing = [c for c in _REQUIRED if c not in normalized_fields]
    if missing:
        return ImportResult(
            created=0,
            skipped=0,
            errors=[
                ImportRowError(row=0, message=f"missing required columns: {', '.join(missing)}")
            ],
        )

    seen_in_file: set[str] = set()

    # rows are 1-indexed from the header; first data row is row 2.
    for i, raw in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        adm = row.get("admission_number", "")
        name = row.get("full_name", "")

        if not adm or not name:
            errors.append(
                ImportRowError(row=i, message="admission_number and full_name are required")
            )
            continue
        if adm in existing_adm or adm in seen_in_file:
            skipped += 1
            continue

        gender = None
        if row.get("gender"):
            try:
                gender = Gender(row["gender"].lower())
            except ValueError:
                errors.append(ImportRowError(row=i, message=f"invalid gender '{row['gender']}'"))
                continue

        status = StudentStatus.active
        if row.get("status"):
            try:
                status = StudentStatus(row["status"].lower())
            except ValueError:
                errors.append(ImportRowError(row=i, message=f"invalid status '{row['status']}'"))
                continue

        class_id = None
        stream_id = None
        if row.get("class"):
            class_id = classes.get(row["class"].lower())
            if class_id is None:
                errors.append(ImportRowError(row=i, message=f"unknown class '{row['class']}'"))
                continue
            if row.get("stream"):
                stream_id = streams.get((class_id, row["stream"].lower()))
                if stream_id is None:
                    errors.append(
                        ImportRowError(row=i, message=f"unknown stream '{row['stream']}' for class")
                    )
                    continue
        elif row.get("stream"):
            errors.append(ImportRowError(row=i, message="stream given without a class"))
            continue

        student = Student(
            school_id=school_id,
            admission_number=adm,
            full_name=name,
            gender=gender,
            nemis_number=row.get("nemis_number") or None,
            status=status,
            class_id=class_id,
            stream_id=stream_id,
        )
        db.add(student)
        await db.flush()
        db.add(Consent(school_id=school_id, student_id=student.id))
        seen_in_file.add(adm)
        created += 1

    await db.flush()
    return ImportResult(created=created, skipped=skipped, errors=errors)
