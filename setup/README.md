# setup

## 01_setup.ps1 – frameworks and environments (run 11.12.2026, all steps OK)

What it does: unpacks the three frameworks from `_import/*.tar` into `<framework>/framework/` (see `../FRAMEWORKS.md`),
checks the file count, creates one Python 3.12 environment per framework (`<framework>/.venv`, via uv), installs the
framework from its folder (non-editable), runs an import test, writes `<framework>/requirements.lock` and points VS Code
to the environment (`<framework>/.vscode/settings.json`).

Run (PowerShell, from the repo folder): `powershell -ExecutionPolicy Bypass -File .\setup\01_setup.ps1`
Prerequisite: uv (`winget install --id=astral-sh.uv -e`, then open a new PowerShell). No API key needed.

Result 11.12.2026 (log `logs/01_setup_20261211_195931.log`, not committed):

| Framework | Files | Python | Packages | Notable versions |
|---|---|---|---|---|
| EDSL | 2108 / 2108 | 3.12.16 | 44 | json-repair 0.28.4, pydantic 2.14.4 (no inference extras yet) |
| SOTOPIA | 307 / 307 | 3.12.16 | 106 | json-repair 0.48.0, litellm 1.113.2, openai 2.54.0, pydantic 2.14.4 |
| Concordia | 1396 / 1396 | 3.12.16 | 33 | numpy 2.5.5, pandas 3.1.2 (no openai client, no embedder yet) |

Notes:
- Installing Concordia writes `concordia/framework/build/` and `gdm_concordia.egg-info/` (ignored by git).
- One harmless warning: `typer==0.29.3` has no extra `all` (SOTOPIA dependency chain).
- Still to add before live runs: provider client for EDSL (`openai`) and Concordia (`openai`), an embedder for Concordia.
