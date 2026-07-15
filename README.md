# ClearSpec — a PRD ambiguity auditor

ClearSpec reviews a requirements document and flags the gaps that turn into
mid-sprint rework: **vague terms, untestable statements, contradictions, missing
edge cases, and undefined terms.** For every flag it produces a location, the
exact quoted text, why it matters, and a clarifying question you can send to the
author. Every quote is **deterministically verified to exist in the source**, so
the tool never shows a fabricated quote.

The core engine depends only on the Python standard library and runs **out of the
box with no API key and no installs** using a built-in offline provider.

---

## 1. Quick start (zero setup)

From the project root (`/Users/sug/clearspec`):

```bash
# Run the audit on the bundled sample spec, using the offline mock provider
python cli.py --file eval/dataset/profile_page.md --doctype feature_prd
```

You should see a health summary, a flag table, and a copy-ready question checklist.

```bash
# Run the test suites (no pytest required)
python tests/test_verify.py
python tests/test_pipeline.py

# Run the evaluation harness (precision / recall per issue type)
python eval/harness.py
```

---

## 1b. Web UI (easiest way to use it)

A zero-dependency local web app — no installs, just run:

```bash
python3 ui.py
# then open http://127.0.0.1:8000 in your browser
```

Paste a spec, pick the document type and model, click **Run audit**, and copy the
clarifying questions. Uses the same pipeline as the CLI. For confidential client
docs, select the **Ollama (local)** model so nothing leaves your machine.

Change the port with `CLEARSPEC_UI_PORT=8090 python3 ui.py`.

## 2. Providers (free options)

ClearSpec is provider-agnostic. Choose with `--provider` or the
`CLEARSPEC_PROVIDER` env var. Resolution order: CLI flag → env var → `mock`.

| Provider | Cost | Data leaves your machine? | Use it for |
|---|---|---|---|
| `mock`   | free | no                | offline development, tests, the eval baseline |
| `ollama` | free | **no** (runs locally) | **confidential client specs** |
| `gemini` | free tier / paid | yes (Google API) | dev & testing on **non-confidential** specs |

### Data-privacy guidance (read before using real client documents)
Client requirement documents are usually confidential. The **free** Gemini tier
may train on your inputs, so do **not** send real client specs to it. For real
client data, either use a **local model via Ollama** (nothing leaves your machine)
or an enterprise-approved endpoint with a no-training guarantee. Because the LLM
layer is a single swappable module, moving from Gemini to Ollama is one env var.

---

## 3. Using Gemini (for Step 12 / dev)

```bash
cp .env.example .env
# edit .env and set:
#   CLEARSPEC_PROVIDER=gemini
#   GEMINI_API_KEY=your_key_here
```

Then:

```bash
python cli.py --file eval/dataset/profile_page.md --provider gemini
python eval/harness.py --provider gemini
```

Your key is read from the environment (or the git-ignored `.env`); it is never
hardcoded or committed.

## 4. Using Ollama (free, local, private)

```bash
# install from https://ollama.com, then:
ollama pull llama3.1:8b
ollama serve
python cli.py --file eval/dataset/profile_page.md --provider ollama
```

---

## 5. How it works (pipeline)

```
ingest ──▶ detect ──▶ verify ──▶ rank ──▶ summarise
```

1. **ingest** (`clearspec/ingest.py`) — splits the doc into labelled sections so
   flags have real locations and contradictions can be compared cross-section.
2. **detect** (`clearspec/detect.py`) — builds a rubric-driven prompt and asks the
   LLM for candidate flags as strict JSON. *Finds* issues only.
3. **verify** (`clearspec/verify.py`) — **deterministic, no LLM.** Drops any flag
   whose quote is not actually in the document (both quotes for a contradiction).
   This separation is what makes a fabricated quote impossible to ship.
4. **rank / summarise** (`clearspec/severity.py`) — orders by severity and leads
   with the top issues so a time-poor reviewer gets value in 30 seconds.
5. **report** (`clearspec/report.py`) — renders three surfaces from the same
   verified data: a table, JSON, and a copy-ready question checklist.

The gap taxonomy lives in `config/rubric.json` (data, not code) — tune detection
by editing it; the eval harness measures the effect.

---

## 6. Robustness: the evaluation harness

`eval/harness.py` runs the pipeline over labelled specs in `eval/dataset/` and
reports **precision / recall / F1 per issue type** (not just one global number,
which would hide a weak category). It includes a messy spec with four planted
issues and a clean spec that should yield zero flags (the best precision test).
Add your own `name.md` + `name.labels.json` pairs to grow the test set — every
user-reported false alarm should become a new case here.

---

## 7. Project layout

```
clearspec/
├── cli.py                     # command-line entry point
├── ui.py                      # zero-dependency web UI server (python3 ui.py)
├── ui/index.html              # the single-page web interface
├── requirements.txt           # optional extras only; core needs no installs
├── .env.example               # copy to .env for keys/provider
├── config/
│   ├── rubric.json            # the gap taxonomy (edit to tune detection)
│   └── doctypes.json          # feature_prd / full_spec / change_request
├── clearspec/                 # the engine (stdlib only)
│   ├── schema.py              # Section, Flag, Report
│   ├── llm.py                 # MockLLM / GeminiLLM / OllamaLLM + get_llm()
│   ├── ingest.py              # section-aware parsing
│   ├── detect.py              # prompt 1: candidate flags
│   ├── verify.py              # deterministic quote-existence guardrail
│   ├── severity.py            # ranking + summary
│   ├── report.py              # table / json / checklist renderers
│   └── pipeline.py            # analyze() orchestration
├── eval/
│   ├── dataset/               # labelled specs (.md + .labels.json)
│   └── harness.py             # precision / recall per issue type
├── tests/
│   ├── test_verify.py         # the guardrail: fabricated quotes are dropped
│   └── test_pipeline.py       # end-to-end on the mock provider
└── api/
    └── main.py                # optional FastAPI service (needs fastapi/uvicorn)
```

---

## 8. Optional: run as an API

```bash
pip install fastapi uvicorn
uvicorn api.main:app --reload
# POST http://127.0.0.1:8000/analyze  {"text": "...", "doctype": "feature_prd"}
```

---

## 9. Adapting it into daily work

- Run it as a **pre-sprint ritual** on every incoming client spec and send the
  question checklist the same day.
- Add a **team glossary** (comma-separated terms via `--glossary`) to kill
  domain-jargon false positives.
- When approved, wire the `/analyze` endpoint into wherever your specs already
  live (Confluence, Jira, Slack) so it meets the document instead of being a
  separate site to remember.
