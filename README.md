# validagent-demonstrators

Demonstrators for the paper "Towards Reusable Generative Agents: A Framework-Independent Representation of Empirically
Grounded Personas" (MDPI Algorithms). The same 157 participants are transferred from one record into EDSL, SOTOPIA and
Concordia, each through its own adapter.

| Folder | Content |
|---|---|
| `record/dieroll_157.json` | the record (see `record/README.md`) |
| `record/adapters/<framework>/` | `mapping.json` (what the framework expects and the rules), `adapter.py`, transfer report for the 157 participants |
| `record/adapters/transfer.py` | the part the three adapters share |
| `<framework>/framework/` | framework code at the commit analysed in the paper, unchanged (`FRAMEWORKS.md`) |
| `<framework>/demo/` | `run_*.py`: the task in the framework, records the prompts and compares them with the transfer; `contrast_*.py`: the same data loaded as a plain table |
| `<framework>/smoke/`, `setup/` | installation and smoke tests |
| `common/` | helpers of the run scripts |

## Run (Windows, from this folder; environments from `setup/01_setup.ps1`)

```
.\sotopia\.venv\Scripts\python.exe record\adapters\sotopia\adapter.py record\dieroll_157.json runs\sotopia
.\sotopia\.venv\Scripts\python.exe sotopia\demo\run_sotopia.py runs\sotopia --record record\dieroll_157.json
```

EDSL and Concordia in the same way (`run_concordia.py` with `--route a` or `--route b`). Without `--model` no language model
is called and the prompts are recorded. With `--model` the key is read from the environment variable `OPENAI_API_KEY`;
live runs need the package `openai` in the environments of EDSL and Concordia (`uv pip install openai`).
