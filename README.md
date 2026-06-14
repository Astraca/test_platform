# Software Quality Analysis and Intelligent Testing Platform

This repository contains a generic platform for managing test assets, executing HTTP API tests,
analyzing quality results, scanning code quality, and supporting AI-assisted test design.

The research analysis system is only one possible system under test. Platform core code must stay
generic and must not hardcode research-analysis-specific fields or workflows.

## Layout

```text
backend/    FastAPI backend managed with uv
frontend/   Vite React TypeScript frontend
testpacks/  System-specific testing assets
docs/       Product and technical specifications
```

## Backend

```bash
cd backend
uv run uvicorn app.main:app --reload
uv run ruff check .
uv run pytest
```

## Frontend

```bash
cd frontend
npm run dev
npm run build
npm run lint
```

## Core Rule

Business-specific fields belong in test packs, fixtures, request bodies, assertions, extractors,
variable context, response snapshots, or tags. They must not become fixed platform core fields.
