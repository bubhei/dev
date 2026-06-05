"""Student service: CRUD, listing with filters, and guardian links.

All reads/writes are RLS-scoped to the current school. Creating a student also
creates a ``pending`` consent record so the biometric consent gate (PRD §15.3)
has something to track from day one.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.academics import SchoolClass, Stream
from app.models.consent import Consent
from app.models.guardian import Guardian, StudentGuardian
from app.models.student import Student, StudentStatus
from app.schemas.guardian import StudentGuardianLink, StudentGuardianUpdate
from app.schemas.student import StudentCreate, StudentUpdate


async def _validate_class_stream(
    db: AsyncSession, class_id: uuid.UUID | None, stream_id: uuid.UUID | None
) -> None:
    if class_id is not None:
        klass = await db.scalar(
            select(SchoolClass).where(SchoolClass.id == class_id, SchoolClass.deleted_at.is_(None))
        )
        if klass is None:
            raise ValidationError("class_id does not exist")
    if stream_id is not None:
        stream = await db.scalar(
            select(Stream).where(Stream.id == stream_id, Stream.deleted_at.is_(None))
        )
        if stream is None:
            raise ValidationError("stream_id does not exist")
        if class_id is not None and stream.class_id != class_id:
            raise ValidationError("stream does not belong to the given class")


async def get_student(db: AsyncSession, student_id: uuid.UUID) -> Student:
    student = await db.scalar(
        select(Student).where(Student.id == student_id, Student.deleted_at.is_(None))
    )
    if student is None:
        raise NotFoundError("Student not found")
    return student


async def create_student(db: AsyncSession, data: StudentCreate, *, school_id: uuid.UUID) -> Student:
    existing = await db.scalar(
        select(Student).where(
            Student.admission_number == data.admission_number, Student.deleted_at.is_(None)
        )
    )
    if existing is not None:
        raise ConflictError(f"Admission number '{data.admission_number}' already exists")
    await _validate_class_stream(db, data.class_id, data.stream_id)

    student = Student(
        school_id=school_id,
        admission_number=data.admission_number,
        full_name=data.full_name,
        gender=data.gender,
        nemis_number=data.nemis_number,
        status=data.status,
        class_id=data.class_id,
        stream_id=data.stream_id,
    )
    db.add(student)
    await db.flush()
    # Track consent from creation (defaults to pending).
    db.add(Consent(school_id=school_id, student_id=student.id))
    await db.flush()
    return student


async def update_student(db: AsyncSession, student_id: uuid.UUID, data: StudentUpdate) -> Student:
    student = await get_student(db, student_id)
    fields = data.model_dump(exclude_unset=True)
    if "class_id" in fields or "stream_id" in fields:
        await _validate_class_stream(
            db,
            fields.get("class_id", student.class_id),
            fields.get("stream_id", student.stream_id),
        )
    for key, value in fields.items():
        setattr(student, key, value)
    await db.flush()
    return student


async def delete_student(db: AsyncSession, student_id: uuid.UUID) -> None:
    student = await get_student(db, student_id)
    student.deleted_at = datetime.now(UTC)
    await db.flush()


async def list_students(
    db: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
    status: StudentStatus | None = None,
    class_id: uuid.UUID | None = None,
    stream_id: uuid.UUID | None = None,
    search: str | None = None,
) -> tuple[list[Student], int]:
    filters = [Student.deleted_at.is_(None)]
    if status is not None:
        filters.append(Student.status == status)
    if class_id is not None:
        filters.append(Student.class_id == class_id)
    if stream_id is not None:
        filters.append(Student.stream_id == stream_id)
    if search:
        like = f"%{search}%"
        filters.append(or_(Student.full_name.ilike(like), Student.admission_number.ilike(like)))

    total = await db.scalar(select(func.count()).select_from(Student).where(*filters))
    rows = await db.scalars(
        select(Student).where(*filters).order_by(Student.full_name).limit(limit).offset(offset)
    )
    return list(rows), int(total or 0)


# ----------------------------------------------------- guardian links
async def link_guardian(
    db: AsyncSession, student_id: uuid.UUID, data: StudentGuardianLink, *, school_id: uuid.UUID
) -> StudentGuardian:
    await get_student(db, student_id)  # 404 if missing
    guardian = await db.scalar(
        select(Guardian).where(Guardian.id == data.guardian_id, Guardian.deleted_at.is_(None))
    )
    if guardian is None:
        raise NotFoundError("Guardian not found")

    existing = await db.scalar(
        select(StudentGuardian).where(
            StudentGuardian.student_id == student_id,
            StudentGuardian.guardian_id == data.guardian_id,
        )
    )
    if existing is not None:
        raise ConflictError("Guardian is already linked to this student")

    if data.is_primary:
        await _clear_primary(db, student_id)

    link = StudentGuardian(
        school_id=school_id,
        student_id=student_id,
        guardian_id=data.guardian_id,
        is_primary=data.is_primary,
        priority=data.priority,
    )
    db.add(link)
    await db.flush()
    return link


async def update_link(
    db: AsyncSession,
    student_id: uuid.UUID,
    guardian_id: uuid.UUID,
    data: StudentGuardianUpdate,
    *,
    school_id: uuid.UUID,
) -> StudentGuardian:
    link = await db.scalar(
        select(StudentGuardian).where(
            StudentGuardian.student_id == student_id,
            StudentGuardian.guardian_id == guardian_id,
        )
    )
    if link is None:
        raise NotFoundError("Guardian is not linked to this student")

    fields = data.model_dump(exclude_unset=True)
    # Promoting to primary demotes any current primary first (one per student).
    if fields.get("is_primary"):
        await _clear_primary(db, student_id)
    for key, value in fields.items():
        setattr(link, key, value)
    await db.flush()
    return link


async def _clear_primary(db: AsyncSession, student_id: uuid.UUID) -> None:
    rows = await db.scalars(
        select(StudentGuardian).where(
            StudentGuardian.student_id == student_id, StudentGuardian.is_primary.is_(True)
        )
    )
    for row in rows:
        row.is_primary = False


async def list_student_guardians(db: AsyncSession, student_id: uuid.UUID) -> list[StudentGuardian]:
    await get_student(db, student_id)
    rows = await db.scalars(
        select(StudentGuardian)
        .where(StudentGuardian.student_id == student_id)
        .order_by(StudentGuardian.priority)
    )
    return list(rows)


async def unlink_guardian(db: AsyncSession, student_id: uuid.UUID, guardian_id: uuid.UUID) -> None:
    link = await db.scalar(
        select(StudentGuardian).where(
            StudentGuardian.student_id == student_id,
            StudentGuardian.guardian_id == guardian_id,
        )
    )
    if link is None:
        raise NotFoundError("Guardian is not linked to this student")
    await db.delete(link)
    await db.flush()
