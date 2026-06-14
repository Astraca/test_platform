"""Code scan business logic."""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.code_scan import CodeScanRun
from app.schemas.code_scan import CodeScanCreate, ScanType

# Whitelisted scan commands — only these are executable
_SCAN_COMMANDS: dict[ScanType, list[str]] = {
    "ruff": ["uv", "run", "ruff", "check", "."],
    "pytest": ["uv", "run", "pytest"],
    "coverage": ["uv", "run", "pytest", "--cov=app", "--cov-report=term-missing"],
    "frontend_lint": ["npm", "run", "lint"],
    "custom": [],  # custom requires explicit command
}

# Maximum stdout/stderr capture size (characters)
_MAX_OUTPUT_SIZE = 200_000


def create_scan(
    db: Session, project_id: int, payload: CodeScanCreate, work_dir: str | None = None
) -> CodeScanRun:
    """Create and execute a code scan synchronously."""
    scan_type: ScanType = payload.scan_type  # type: ignore[assignment]

    if scan_type == "custom":
        raise ValueError("Custom scan type requires a specific command — not supported in MVP")

    command_parts = _SCAN_COMMANDS.get(scan_type)
    if command_parts is None:
        raise ValueError(f"Unknown scan type: {scan_type}")

    if not command_parts:
        raise ValueError(f"No command configured for scan type: {scan_type}")

    command = " ".join(command_parts)
    target_path = payload.target_path or work_dir or "."

    scan = CodeScanRun(
        project_id=project_id,
        scan_type=scan_type,
        target_path=target_path,
        command=command,
        status="running",
        started_at=datetime.now(UTC),
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)

    # Execute the scan
    try:
        result = subprocess.run(
            command_parts,
            cwd=target_path,
            capture_output=True,
            text=True,
            timeout=300,  # 5 min timeout
        )
        stdout = result.stdout
        stderr = result.stderr

        scan.stdout = stdout[:_MAX_OUTPUT_SIZE] if stdout else None
        scan.stderr = stderr[:_MAX_OUTPUT_SIZE] if stderr else None
        scan.status = "completed"

        # Count issues from output (ruff: each issue on a line; pytest: count FAILED)
        if scan_type == "ruff":
            scan.issue_count = _count_ruff_issues(stdout)
        elif scan_type in ("pytest", "coverage"):
            scan.issue_count = _count_pytest_issues(stdout) + _count_pytest_issues(stderr)
        elif scan_type == "frontend_lint":
            scan.issue_count = _count_lint_issues(stdout)

    except subprocess.TimeoutExpired as exc:
        scan.status = "failed"
        scan.stderr = f"Scan timed out after 300s\n{exc}"
    except Exception as exc:
        scan.status = "failed"
        scan.stderr = str(exc)
    finally:
        scan.finished_at = datetime.now(UTC)

    db.commit()
    db.refresh(scan)
    return scan


def list_scans(db: Session, project_id: int) -> list[CodeScanRun]:
    """List code scans for a project."""
    statement = (
        select(CodeScanRun)
        .where(CodeScanRun.project_id == project_id)
        .order_by(CodeScanRun.id.desc())
    )
    return list(db.scalars(statement).all())


def get_scan(db: Session, scan_id: int) -> CodeScanRun | None:
    """Return a code scan by id."""
    return db.get(CodeScanRun, scan_id)


# ── helpers ───────────────────────────────────────────────────────────────


def _count_ruff_issues(stdout: str) -> int:
    """Count ruff issues from output lines."""
    if not stdout:
        return 0
    # ruff output: each issue is on a line with a code like E501, F401, etc.
    count = 0
    for line in stdout.splitlines():
        line = line.strip()
        if line and not line.startswith("Found") and not line.startswith("All checks"):
            # Heuristic: ruff error lines contain a path:line:col: code
            if ":" in line and any(
                code in line for code in ["E", "F", "I", "UP", "B", "C", "N", "D", "S"]
            ):
                count += 1
    return count


def _count_pytest_issues(text: str) -> int:
    """Count pytest failures from output."""
    if not text:
        return 0
    for line in text.splitlines():
        line = line.strip()
        if line.endswith("failed") or line.endswith("failures"):
            parts = line.split()
            if parts:
                try:
                    return int(parts[0])
                except ValueError:
                    pass
    return 0


def _count_lint_issues(stdout: str) -> int:
    """Count lint issues (npm lint)."""
    if not stdout:
        return 0
    count = 0
    for line in stdout.splitlines():
        line = line.strip()
        if line and ("error" in line.lower() or "warning" in line.lower()):
            count += 1
    return count
