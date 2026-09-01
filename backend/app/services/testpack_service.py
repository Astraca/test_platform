"""Test pack business logic."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.testpack import TestPack
from app.testpacks.importer import import_manifest
from app.testpacks.loader import list_available_packs, load_manifest
from app.testpacks.validator import validate_manifest


def get_available_packs() -> list[dict]:
    """List test packs available on disk."""
    packs: list[dict] = []
    for name in list_available_packs():
        try:
            manifest = load_manifest(name)
            packs.append(
                {
                    "name": manifest.metadata.name,
                    "version": manifest.metadata.version,
                    "target_type": manifest.metadata.target_type,
                    "description": manifest.metadata.description,
                    "cases_count": len(manifest.cases),
                    "suites_count": len(manifest.suites),
                }
            )
        except Exception:
            packs.append(
                {
                    "name": name,
                    "version": "unknown",
                    "target_type": "unknown",
                    "description": None,
                    "cases_count": 0,
                    "suites_count": 0,
                }
            )
    return packs


def import_pack(db: Session, pack_name: str) -> TestPack:
    """Load and validate a test pack from disk, record metadata in DB."""
    # Check if already imported
    existing = db.scalars(select(TestPack).where(TestPack.name == pack_name)).first()
    if existing is not None:
        return existing

    manifest = load_manifest(pack_name)
    validate_manifest(manifest)

    tp = TestPack(
        name=manifest.metadata.name,
        version=manifest.metadata.version,
        description=manifest.metadata.description,
        target_type=manifest.metadata.target_type,
        source_path=f"testpacks/{pack_name}",
        imported_at=datetime.now(UTC),
        created_at=datetime.now(UTC),
    )
    db.add(tp)
    db.commit()
    db.refresh(tp)
    return tp


def apply_pack(db: Session, project_id: int, pack_name: str) -> dict:
    """Import a test pack and apply its assets to a project."""
    manifest = load_manifest(pack_name)
    warnings = validate_manifest(manifest)

    # Ensure pack is registered
    existing = db.scalars(select(TestPack).where(TestPack.name == pack_name)).first()
    if existing is None:
        tp = TestPack(
            name=manifest.metadata.name,
            version=manifest.metadata.version,
            description=manifest.metadata.description,
            target_type=manifest.metadata.target_type,
            source_path=f"testpacks/{pack_name}",
            imported_at=datetime.now(UTC),
            created_at=datetime.now(UTC),
        )
        db.add(tp)
        db.commit()
    else:
        existing.imported_at = datetime.now(UTC)
        db.commit()

    result = import_manifest(db, project_id, manifest)
    result["warnings"].extend(warnings)
    return result


def list_imported_packs(db: Session) -> list[TestPack]:
    """List test packs that have been imported."""
    return list(db.scalars(select(TestPack).order_by(TestPack.id)).all())


def get_pack(db: Session, pack_id: int) -> TestPack | None:
    """Get a test pack by id."""
    return db.get(TestPack, pack_id)


def delete_imported_pack(db: Session, pack: TestPack) -> None:
    """Remove only a test pack's imported registry record."""
    db.delete(pack)
    db.commit()
