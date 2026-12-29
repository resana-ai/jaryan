# Issue BE-003: `uv run` Virtualenv Trampoline Path Failure on Windows

## Metadata
- **Issue ID**: BE-003
- **Severity**: Medium
- **Category**: Developer Experience & Tooling
- **Component**: Workspace Root / uv Virtual Environment
- **Applicable Standards**:
  - `docs/rules/engineering-handbook.md §3` (uv toolchain)
  - `docs/rules/engineering-handbook.md §5` (Makefile: uv run pytest)

---

## 1. Description & Code Evidence

When executing commands through `uv run` in the workspace root on Windows environments:
```powershell
uv run pytest
```
The execution fails with the error:
```text
error: uv trampoline failed to canonicalize script path
```

This error occurs because `uv`'s launcher shim trampoline encounters path resolution issues when resolving virtual environment scripts (`.venv\Scripts\pytest.exe`) on certain Windows path configurations with symlinks or deep workspace junction paths.

---

## 2. Impact & Risk Analysis

1. **Local Developer Workflow Disruption**: Developers attempting to run `make test` or `uv run pytest` directly from PowerShell/CMD receive an immediate fatal error.
2. **Workaround Dependency**: Developers must bypass `uv run` by explicitly referencing `.venv\Scripts\python -m pytest`, which creates friction and breaks standard Makefile commands.

---

## 3. Expected Architecture per Handbook

Running `make test` or `uv run pytest` should seamlessly invoke the installed tools across Linux, macOS, and Windows.

---

## 4. Remediation Steps

1. **Recreate Virtualenv with Canonical Paths**: Run `uv venv --python 3.14 --allow-existing` to regenerate binary wrappers.
2. **Update Root Makefile for Cross-Platform Reliability**:
   Update `Makefile` to detect Windows shells or use python module invocations:
   ```makefile
   PYTHON ?= uv run python
   TEST ?= $(PYTHON) -m pytest
   ```
3. **Document Windows Invocation**: Detail the direct `.venv\Scripts\python -m pytest` fallback in the local setup guide.
