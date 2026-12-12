# Development notes

Nassikh is an offline-first Android application with one canonical Python core.

## Repository layout

- `nassikh-core/`: SQLite schema, Arabic normalization, FTS5 search, ingestion, backup, CLI, and tests.
- `nassikh-android/`: Jetpack Compose UI and a thin Chaquopy bridge to `nassikh-core`.
- `.github/workflows/build-apk.yml`: debug APK build and release artifact.

## Design rules

- Keep the canonical data and business logic in `nassikh-core`.
- Keep Android code focused on UI, file pickers, and platform integration.
- Do not add network access, cloud synchronization, Telegram integration, OCR, or heavy models without a separate design decision.
- Preserve original text. Normalize only the indexed copy.
- Never upload real client or case data to GitHub issues, logs, or test fixtures.

## Local checks

```bash
PYTHONPATH=nassikh-core python3 -m compileall -q nassikh-core
PYTHONPATH=nassikh-core python3 -m pytest -q
```

The Android build runs in GitHub Actions because the repository currently does not include a Gradle wrapper.

## Suggested issue format

- Device and Android version.
- App version or Git commit.
- Steps to reproduce.
- Expected result.
- Actual result.
- A redacted example, never private legal material.
