# Smoke tests without a language model – findings (11.12.2026)

Status: smoke (two invented persons, `personas/synthetic/smoke_persons.json`; simple ad-hoc mappings, not the final adapters).
Run: `setup/02_smoke.ps1`, outputs in `runs/smoke/<framework>/20261211_2135xx/` (not in git). No model, no key.
All three frameworks run with our persons at the pinned commits; no held-out value reached any prompt.

## EDSL (`edsl/smoke/smoke_dry.py`)
- `Jobs.prompts()` gives the exact prompts offline; a full run with the built-in test model completes with
  `disable_remote_inference=True` (no key, no network needed).
- Default rendering: the persona is a Python dict in the system prompt, with technical keys:
  `Your traits: {'demo_age': 34, 'trait_honesty_humility': 4.2, ...}`.
- With a codebook: one line per trait, `Honesty-Humility (HEXACO, scale 1-5): 4.2`. Scale and instrument appear only
  because the adapter wrote them into the label; EDSL has no field for them.
- Instruction text goes into the system prompt; the question (with scenario value) into the user prompt.

## SOTOPIA (`sotopia/smoke/smoke_dry.py`; model call replaced by a recording stub)
- Runs without Redis (`SOTOPIA_STORAGE_BACKEND=local`).
- Missing age is filled silently: profile field `age = 0`, rendered as "Kim Novak is a 0-year-old ...".
- Gender outside Man/Woman/Nonbinary ("diverse") renders as empty: "0-year-old  sales representative".
- `public_info` (here a first-person self-description) is inserted into a third-person bio:
  "Anna Berger is a 34-year-old female nurse. ... I grew up on a farm ..." → voice must be the adapter's decision (R5).
- Empty `secret` still renders the label "Anna's secrets: ".
- `big_five` was filled but is not rendered; only `personality_and_values` reaches the prompt.
- The defect reaches the seller only through the private goal; the buyer sees "Unknown" for her background and goal.
- Every action call is one user message; structured output (JSON schema) requested; temperature 0.7 is sent
  → to check with the chosen model in the first live run.

## Concordia (`concordia/smoke/smoke_dry.py`; recording version of Concordia's debug model)
- The game master asks the model which kind of action comes next and needs a JSON action spec as answer; the debug
  model had to return a valid spec for the run to proceed.
- Documented route (`player_specific_context`): the person's units appear only in the prompts that generate the
  backstory (6 calls). The agent's own action prompt contains none of them; its memory holds only the LLM-written
  text (here placeholder). The LLM is asked for gender and birth year although the context states them.
- Verbatim route (`player_specific_memories` + `skip_formative_memories_for`): each unit becomes a memory
  "[observation] [about me] ...", and the agent's perception and action prompts contain them.
- In the verbatim route the game master also receives the person data ("Anna Berger remembers: \"[about me] Age: 34\"")
  → audience of persona content includes the game master (R4).
