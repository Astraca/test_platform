"""Test pack loader — reads metadata, suite, and case YAML from disk."""

from __future__ import annotations

from pathlib import Path

import yaml

from app.schemas.testpack import (
    TestPackCaseDef,
    TestPackCaseStep,
    TestPackManifest,
    TestPackMetadata,
    TestPackSuiteDef,
)

_TESTPACKS_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent / "testpacks"


def _find_testpack_root() -> Path:
    """Resolve the testpacks directory on disk."""
    if _TESTPACKS_ROOT.is_dir():
        return _TESTPACKS_ROOT
    # Fallback: look relative to cwd
    cwd = Path.cwd()
    candidate = cwd / "testpacks"
    if candidate.is_dir():
        return candidate
    raise FileNotFoundError("Cannot locate testpacks/ directory")


def list_available_packs() -> list[str]:
    """List available test pack names on disk."""
    root = _find_testpack_root()
    names: list[str] = []
    for entry in sorted(root.iterdir()):
        if entry.is_dir() and (entry / "metadata.yaml").is_file():
            names.append(entry.name)
    return names


def load_manifest(pack_name: str) -> TestPackManifest:
    """Load and parse a complete test pack manifest."""
    root = _find_testpack_root()
    pack_dir = root / pack_name
    if not pack_dir.is_dir():
        raise FileNotFoundError(f"Test pack not found: {pack_name}")

    metadata = _load_metadata(pack_dir)
    cases = _load_cases(pack_dir)
    suites = _load_suites(pack_dir)

    return TestPackManifest(metadata=metadata, suites=suites, cases=cases)


def _load_metadata(pack_dir: Path) -> TestPackMetadata:
    """Load and parse metadata.yaml."""
    metadata_path = pack_dir / "metadata.yaml"
    if not metadata_path.is_file():
        raise FileNotFoundError(f"metadata.yaml not found in {pack_dir}")

    with open(metadata_path, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    return TestPackMetadata(
        name=raw.get("name", pack_dir.name),
        version=str(raw.get("version", "0.1.0")),
        target_type=raw.get("target_type", "generic_api"),
        description=raw.get("description"),
        required_features=raw.get("required_features", []) or [],
    )


def _load_cases(pack_dir: Path) -> list[TestPackCaseDef]:
    """Load all case YAML files from the cases/ directory."""
    cases_dir = pack_dir / "cases"
    if not cases_dir.is_dir():
        return []

    case_defs: list[TestPackCaseDef] = []
    for entry in sorted(cases_dir.iterdir()):
        if not entry.is_file():
            continue
        if entry.suffix.lower() not in (".yaml", ".yml"):
            continue
        if entry.name.startswith("."):
            continue

        with open(entry, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

        steps_raw = raw.get("steps") or []
        steps = [
            TestPackCaseStep(
                name=step.get("name", f"step-{i}"),
                method=step.get("method", "GET"),
                path=step.get("path", "/"),
                headers=step.get("headers") or {},
                query_params=step.get("query_params") or {},
                request_body=step.get("request_body"),
                form_data=step.get("form_data"),
                file_refs=step.get("file_refs"),
                assertions=step.get("assertions") or [],
                extractors=step.get("extractors") or [],
                continue_on_failure=step.get("continue_on_failure", False),
                timeout_seconds=step.get("timeout_seconds"),
            )
            for i, step in enumerate(steps_raw)
        ]

        case_defs.append(
            TestPackCaseDef(
                name=raw.get("name", entry.stem),
                case_type=raw.get("case_type", "api"),
                priority=raw.get("priority", "P2"),
                description=raw.get("description"),
                tags=raw.get("tags") or [],
                steps=steps,
            )
        )

    return case_defs


def _load_suites(pack_dir: Path) -> list[TestPackSuiteDef]:
    """Load all suite YAML files from the suites/ directory."""
    suites_dir = pack_dir / "suites"
    if not suites_dir.is_dir():
        return []

    suite_defs: list[TestPackSuiteDef] = []
    for entry in sorted(suites_dir.iterdir()):
        if not entry.is_file():
            continue
        if entry.suffix.lower() not in (".yaml", ".yml"):
            continue
        if entry.name.startswith("."):
            continue

        with open(entry, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

        suite_defs.append(
            TestPackSuiteDef(
                name=raw.get("name", entry.stem),
                description=raw.get("description"),
                tags=raw.get("tags") or [],
                suite_variables=raw.get("suite_variables") or {},
                setup_steps=raw.get("setup_steps") or [],
                teardown_steps=raw.get("teardown_steps") or [],
                cases=raw.get("cases") or [],
            )
        )

    return suite_defs
