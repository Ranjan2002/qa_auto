# MirrorMind — System Architecture

> **MirrorMind** is an autonomous AI Manual QA Engineer for **parity testing** between an
> Original web application and its Clone. It explores, reasons, acts, compares, remembers,
> and reports — behaving like a senior manual QA engineer, not a scripted test runner.

**Status:** Architecture v1 (design only — no implementation)
**Target runtime:** Python 3.12, fully async
**Audience:** Engineering team, contributors, reviewers

---

## 1. Guiding Philosophy

MirrorMind is **not** a Selenium/Playwright test suite. The distinction is architectural, not
cosmetic:

| Traditional automation | MirrorMind |
| --- | --- |
| Human writes selectors & assertions | System discovers structure and infers intent |
| Fixed, brittle scripts | Adaptive, goal-driven exploration |
| Pass/fail on hardcoded expectations | Comparative reasoning between two live apps |
| No memory | Learns from runs and confirmed bugs |
| Application logic in the test code | Application logic is *never* hardcoded |

The system is a **perception → reasoning → action → comparison → memory** loop wrapped around a
browser. LLM reasoning is a *pluggable capability*, never the load-bearing wall — every
LLM-driven decision has a deterministic fallback and every LLM output is schema-validated.

**Non-negotiable principles**

- **No hardcoded application logic.** Zero knowledge of any specific app baked into core code.
- **Configuration-driven.** Behavior is shaped by config + plugins, not code edits.
- **Deterministic core, probabilistic edges.** LLM lives behind interfaces at the edges.
- **Everything is observable.** Structured logging, tracing, and artifacts for every step.
- **Idempotent & resumable.** Runs can be paused, resumed, and replayed from memory.
- **Testable by construction.** Ports & adapters everywhere; no hidden I/O.

---

## 2. High-Level Architecture

MirrorMind follows **Clean Architecture** (Hexagonal / Ports & Adapters). Dependencies point
**inward**; the domain core knows nothing about Playwright, LLM vendors, databases, or HTTP.

```
┌───────────────────────────────────────────────────────────────────────────┐
│                          INTERFACE LAYER                                    │
│   CLI  ·  Dashboard (web)  ·  REST/WebSocket API  ·  Scheduled jobs         │
└───────────────────────────────┬───────────────────────────────────────────┘
                                 │  (commands / queries)
┌───────────────────────────────▼───────────────────────────────────────────┐
│                        APPLICATION LAYER (Orchestration)                    │
│   Use cases / Orchestrator: "Run a parity session", "Compare workflow X"    │
│   Coordinates crawler, explorer, planner, comparator, reporter, memory      │
└───────────────────────────────┬───────────────────────────────────────────┘
                                 │  (domain ports / interfaces)
┌───────────────────────────────▼───────────────────────────────────────────┐
│                            DOMAIN LAYER (Core)                              │
│   Entities & value objects: PageModel, Workflow, ActionStep, Observation,   │
│   Difference, BugReport, ParitySession, DomSnapshot, MemoryRecord           │
│   Domain services & policies: parity rules, diff scoring, dedup logic       │
│   Ports (abstract): BrowserPort, ReasonerPort, MemoryPort, ReporterPort ... │
└───────────────────────────────┬───────────────────────────────────────────┘
                                 │  (adapters implement ports)
┌───────────────────────────────▼───────────────────────────────────────────┐
│                       INFRASTRUCTURE LAYER (Adapters)                       │
│  Browser(Playwright) · LLM(Anthropic/OpenAI/local) · Vector store · SQL DB  │
│  Object storage (screenshots) · Plugin loader · Config · Telemetry sinks    │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Why this shape:** the two hardest-to-stabilize dependencies — the *browser driver* and the
*LLM* — are the ones most likely to change (Playwright → CDP, Anthropic → local model). Keeping
them as adapters behind ports means the reasoning/comparison core stays stable while the volatile
edges evolve.

### 2.1 The Core Loop (Perceive → Reason → Act → Compare → Remember)

```
        ┌──────────────┐
        │  Orchestrator│◄────────────── Memory (recall prior runs, known bugs)
        └──────┬───────┘
               │ pick next goal
        ┌──────▼───────┐
        │   Explorer   │ perceive current state of BOTH apps
        └──────┬───────┘
               │ observations
        ┌──────▼───────┐
        │   Planner    │ decide next action (LLM + heuristics)
        └──────┬───────┘
               │ ActionStep
        ┌──────▼───────┐
        │   Browser    │ execute identical action on Original & Clone
        └──────┬───────┘
               │ paired Observations + screenshots
        ┌──────▼───────┐
        │  Comparator  │ diff UI / DOM / behavior / navigation / state
        └──────┬───────┘
               │ Differences
        ┌──────▼───────┐
        │   Reporter   │ triage → dedup → BugReport
        └──────┬───────┘
               │
        ┌──────▼───────┐
        │    Memory    │ persist session, learn from confirmed bugs
        └──────────────┘
```

The two applications are driven in **lockstep**: every action is applied to Original and Clone
under the same input, then their resulting states are compared. This "dual-driver" pattern is
central and is expressed as a domain concept (`ParitySession` holds two `AppSession`s).

---

## 3. Repository / Folder Structure

```
mirrormind/
├── pyproject.toml                 # Poetry/uv, deps, tooling config
├── README.md
├── LICENSE
├── .env.example                   # documented environment variables
├── docker/                        # Dockerfile, compose, browser image
├── configs/                       # YAML/TOML config profiles (dev, ci, prod)
│   ├── default.yaml
│   ├── comparison-rules/          # declarative parity rules (no code)
│   └── selectors/                 # optional selector hints per-app (data, not logic)
│
├── src/mirrormind/
│   ├── __init__.py
│   ├── domain/                    # ← Clean Architecture core (no I/O, no vendors)
│   │   ├── entities/              # PageModel, Workflow, BugReport, ParitySession...
│   │   ├── value_objects/         # Url, Selector, Screenshot, DiffScore, Severity
│   │   ├── ports/                 # abstract interfaces (Protocols/ABCs)
│   │   └── services/              # pure domain logic (diff scoring, dedup, policies)
│   │
│   ├── application/               # use cases / orchestration
│   │   ├── orchestrator.py        # the core loop conductor
│   │   ├── use_cases/             # RunParitySession, CompareWorkflow, ...
│   │   └── dto/                   # command/result data-transfer objects
│   │
│   ├── browser/                   # Browser adapter(s)
│   │   ├── playwright_browser.py  # implements BrowserPort
│   │   ├── session.py             # AppSession, context/page lifecycle
│   │   ├── interactions/          # click, type, upload, wait strategies
│   │   ├── capture/               # screenshots, DOM snapshot, a11y tree, network
│   │   └── stealth/               # anti-bot, viewport, locale normalization
│   │
│   ├── crawler/                   # breadth-first structural discovery
│   │   ├── crawler.py             # frontier, URL scoping, dedup
│   │   ├── url_frontier.py        # queue + visited set + politeness
│   │   └── sitemap.py             # builds app graph (nodes = states, edges = actions)
│   │
│   ├── explorer/                  # perception + semantic understanding of a state
│   │   ├── explorer.py
│   │   ├── page_understanding.py  # forms, nav, CTAs, roles from DOM + a11y tree
│   │   ├── element_ranker.py      # what's worth interacting with (heuristic + LLM)
│   │   └── state_fingerprint.py   # stable hash of a UI state for dedup/memory
│   │
│   ├── planner/                   # decides next action / workflow (the "brain")
│   │   ├── planner.py             # goal selection, action proposal
│   │   ├── strategies/            # pluggable: exploratory, workflow-driven, regression
│   │   ├── reasoner_port_impl/    # LLM-backed reasoning behind ReasonerPort
│   │   └── prompt_templates/      # versioned prompts (data, not code paths)
│   │
│   ├── comparator/                # the parity engine
│   │   ├── comparator.py          # orchestrates all comparison dimensions
│   │   ├── ui_diff/               # visual: screenshot diff, layout, styles
│   │   ├── dom_diff/              # structural DOM/a11y tree diff
│   │   ├── behavior_diff/         # navigation, state transitions, responses
│   │   ├── content_diff/          # text/semantic diff (LLM-assisted, tolerant)
│   │   └── scoring.py             # weight + threshold → Difference severity
│   │
│   ├── memory/                    # persistence + learning
│   │   ├── run_store.py           # sessions, steps, artifacts (SQL)
│   │   ├── knowledge_base.py      # confirmed bugs, false positives (learning)
│   │   ├── vector_index.py        # semantic recall of states/workflows/bugs
│   │   └── repositories/          # implement MemoryPort
│   │
│   ├── reporter/                  # bug report generation
│   │   ├── reporter.py            # triage, dedup, severity assignment
│   │   ├── templates/             # Markdown/HTML/JSON/JUnit report templates
│   │   ├── renderers/             # per-format renderers
│   │   └── evidence.py            # attaches screenshots, diffs, repro steps
│   │
│   ├── plugins/                   # plugin architecture (extension points)
│   │   ├── registry.py            # discovery + lifecycle
│   │   ├── hookspecs.py           # defined extension hooks (pluggy)
│   │   └── builtin/               # first-party plugins (auth flows, custom diffs)
│   │
│   ├── dashboard/                 # web UI for monitoring & triage
│   │   ├── api/                   # REST + WebSocket (FastAPI)
│   │   ├── web/                   # frontend assets (served or separate SPA)
│   │   └── live/                  # real-time run streaming, screenshot feed
│   │
│   ├── cli/                       # command-line entrypoint
│   │   ├── main.py                # Typer app
│   │   └── commands/              # run, replay, report, memory, plugins
│   │
│   ├── models/                    # shared Pydantic models & schemas
│   │   ├── config_models.py       # validated configuration schema
│   │   ├── llm_schemas.py         # structured-output schemas for the LLM
│   │   └── report_models.py       # BugReport, Difference serialization models
│   │
│   ├── utils/                     # cross-cutting helpers (no domain logic)
│   │   ├── logging.py             # structured logging setup
│   │   ├── tracing.py             # OpenTelemetry spans
│   │   ├── async_utils.py         # concurrency limiters, retries, timeouts
│   │   ├── hashing.py             # content/state fingerprints
│   │   └── di.py                  # dependency-injection container wiring
│   │
│   └── config/                    # config loading + composition
│       └── loader.py              # env + file + profile → validated ConfigModel
│
├── tests/
│   ├── unit/                      # pure domain & service tests (fast, no I/O)
│   ├── integration/               # adapters against real/mock browser & LLM
│   ├── e2e/                       # full loop against sample twin apps
│   ├── fixtures/                  # sample DOMs, snapshots, recorded LLM responses
│   └── contract/                  # port contract tests (every adapter must pass)
│
└── docs/
    ├── ARCHITECTURE.md            # this document
    ├── adr/                       # Architecture Decision Records
    ├── plugins.md                 # how to write a plugin
    ├── configuration.md
    └── runbook.md                 # operating & troubleshooting
```

---

## 4. Module Responsibilities

### 4.1 `domain/` — The Core
Pure Python. No Playwright, no HTTP, no LLM SDKs, no DB. Holds the **entities**, **value
objects**, **ports** (abstract interfaces), and **pure domain services** (diff scoring, dedup,
parity policies). If it can't be unit-tested in-memory in milliseconds, it doesn't belong here.

**Key entities:** `ParitySession`, `AppSession`, `PageModel`, `Workflow`, `ActionStep`,
`Observation`, `DomSnapshot`, `Difference`, `BugReport`, `MemoryRecord`.

### 4.2 `application/` — Orchestration / Use Cases
The **Orchestrator** conducts the perceive→reason→act→compare→remember loop. Use cases are the
system's verbs (`RunParitySession`, `CompareWorkflow`, `ReplaySession`). This layer depends only
on domain **ports**, never on concrete adapters — the DI container injects implementations.

### 4.3 `browser/` — Browser Control (Adapter)
Implements `BrowserPort`. Wraps Playwright; manages contexts/pages, executes interactions,
captures **screenshots, DOM snapshots, accessibility tree, console logs, and network traffic**.
Normalizes environment (viewport, locale, timezone, animations off) so the two apps are compared
under **identical, deterministic conditions** — critical for reducing false diffs.

### 4.4 `crawler/` — Structural Discovery
Breadth-first discovery of reachable states. Maintains a **URL frontier** with scoping and
politeness, deduplicates via state fingerprints, and builds an **app graph** (nodes = UI states,
edges = actions). Runs on both apps to produce comparable structural maps.

### 4.5 `explorer/` — Perception & Understanding
Turns a raw page into a semantic `PageModel`: forms, navigation, CTAs, roles, and interactive
affordances derived from the **DOM + accessibility tree** (not brittle CSS selectors). Ranks
elements by interaction value (heuristics first, LLM to break ties). Produces a stable
`state_fingerprint` used everywhere for dedup and memory recall.

### 4.6 `planner/` — Decision Making ("The Brain")
Selects goals and proposes the next action or workflow. Pluggable **strategies** (exploratory,
workflow-driven, regression-focused). LLM reasoning sits behind `ReasonerPort` with
**schema-validated structured output** and deterministic heuristic fallbacks. Prompts are
**versioned data** in `prompt_templates/`, never hardcoded control flow.

> **Decision (v1): heuristics-first + LLM assist.** Deterministic element ranking and workflow
> discovery drive the planner; the LLM is invoked only to break ties and resolve ambiguity. This
> keeps runs cheaper, reproducible, and replayable, and makes the planner unit-testable without a
> live model. The path to fuller LLM-driven autonomy is a later strategy plugin, not a rewrite.

### 4.7 `comparator/` — The Parity Engine
The heart of parity testing. Compares across independent, weighted dimensions:
- **UI diff** — visual screenshot diff, layout, computed styles.
- **DOM diff** — structural + accessibility-tree diff.
- **Behavior diff** — navigation, state transitions, network responses, redirects.
- **Content diff** — text/semantic comparison, tolerant to dynamic data (dates, IDs) via
  normalization + optional LLM semantic equivalence.

Each dimension emits candidate `Difference`s; `scoring.py` weights and thresholds them into
severity. **Comparison rules are declarative config** (`configs/comparison-rules/`) so tuning
tolerance never requires code changes.

### 4.8 `memory/` — Persistence & Learning
Three concerns: **RunStore** (relational: sessions, steps, artifacts), **KnowledgeBase**
(confirmed bugs, false positives → suppression/priority learning), and **VectorIndex** (semantic
recall of states/workflows/bugs). Implements `MemoryPort`. This is what lets MirrorMind
"remember previous runs" and "learn from confirmed bugs."

### 4.9 `reporter/` — Bug Reporting
Triages differences, **deduplicates** against memory (don't re-report known/confirmed/false
positives), assigns severity, and renders professional reports (Markdown/HTML/JSON/JUnit) with
**evidence**: screenshots, side-by-side diffs, and reproducible step sequences.

### 4.10 `plugins/` — Extensibility
Plugin architecture via **pluggy** hookspecs. Extension points: custom auth flows, app-specific
data normalizers, custom comparison dimensions, custom reporters, custom planner strategies.
First-party plugins live in `builtin/`. Enables the open-source community to extend without
forking core.

### 4.11 `dashboard/` — Monitoring & Triage UI
FastAPI backend (REST + WebSocket) streaming live runs, screenshot feeds, and diffs. Human triage
of reports feeds back into `memory/` (confirm bug / mark false positive) — the human-in-the-loop
that trains the system toward minimal intervention.

### 4.12 `cli/` — Command Line
Typer-based entrypoint: `run`, `replay`, `report`, `memory`, `plugins`. The primary automation/CI
interface.

### 4.13 `models/` — Shared Schemas
Pydantic models for **config**, **LLM structured output**, and **report serialization**. Enforces
strong typing at every boundary and validates all external/LLM input.

### 4.14 `utils/` — Cross-Cutting Concerns
Structured logging, OpenTelemetry tracing, async concurrency/retry/timeout helpers, hashing, and
the **DI container wiring**. Strictly no domain logic.

### 4.15 `config/` — Configuration
Composes env vars + files + profiles into a single **validated `ConfigModel`**. Configuration is
the primary behavior-shaping mechanism.

### 4.16 `tests/` — Testing
`unit` (pure, fast), `integration` (adapters vs mocks/real), `e2e` (full loop against sample twin
apps), `contract` (every adapter must satisfy its port's contract tests), plus recorded fixtures
(DOMs, snapshots, canned LLM responses) for deterministic replay.

### 4.17 `docs/` — Documentation
Architecture, ADRs, plugin/config guides, and an operational runbook.

---

## 5. Data Flow

**A single parity step, end to end:**

1. **Orchestrator** asks **Memory** for context (visited states, known bugs, prior goals).
2. **Orchestrator** requests the current perception from **Explorer** for both `AppSession`s.
3. **Explorer** uses **Browser** to capture DOM + a11y tree + screenshot → builds two
   `PageModel`s and `state_fingerprint`s.
4. **Planner** receives the (Original) `PageModel` + goal + memory, proposes an `ActionStep`
   (LLM via `ReasonerPort`, validated against schema; heuristic fallback on failure).
5. **Orchestrator** dispatches the *same* `ActionStep` to **Browser** for Original **and** Clone
   under identical conditions.
6. **Browser** returns paired `Observation`s (post-action DOM/a11y/screenshot/network/console).
7. **Comparator** runs all dimensions → emits weighted `Difference`s.
8. **Reporter** triages + dedups against **Memory** → creates/updates `BugReport`s with evidence.
9. **Memory** persists the step, artifacts, and any new findings; updates the app graph.
10. **Dashboard** streams the step live; human triage decisions flow back into **Memory**.
11. Loop continues until goals exhausted / budget reached / coverage target met.

```
Memory ──recall──► Orchestrator ──► Explorer ──► Browser(capture)
                        │                              │
                        ▼                              ▼
                     Planner ◄──PageModel── (Original) PageModel×2
                        │
                   ActionStep
                        │
          ┌─────────────┴─────────────┐
          ▼                           ▼
   Browser(Original)           Browser(Clone)
          │                           │
          └────► Observation×2 ◄──────┘
                        │
                   Comparator ──► Difference[] ──► Reporter ──► BugReport[]
                        │                                            │
                        └───────────────► Memory ◄───────────────────┘
                                            ▲
                                    Dashboard (human triage)
```

**Artifact flow:** screenshots/snapshots → object storage; metadata + references → SQL; semantic
vectors → vector index. Reports reference artifacts by URI, never inline blobs.

---

## 6. Technology Choices

| Concern | Choice | Rationale |
| --- | --- | --- |
| Language | **Python 3.12** | Async maturity, typing, ecosystem; per requirement. |
| Packaging | **uv** (or Poetry) | Fast, reproducible, lockfile-driven. |
| Async runtime | **asyncio** + **anyio** | Structured concurrency; testable. |
| Browser | **Playwright (async)** | Best-in-class automation, network/a11y capture, contexts. |
| Typing/validation | **Pydantic v2** | Strong typing at boundaries; LLM structured output. |
| CLI | **Typer** | Ergonomic, typed CLI. |
| API/Dashboard | **FastAPI + WebSocket** | Async, typed, live streaming. |
| DI | **`dependency-injector`** (or lightweight custom) | Explicit wiring, testability. |
| Plugins | **pluggy** | Battle-tested hook system (pytest uses it). |
| Relational store | **PostgreSQL** + **SQLAlchemy 2.0 async** | Sessions, steps, reports. |
| Vector store | **pgvector** (start) → Qdrant (scale) | Reuse Postgres early; swap via port. |
| Object storage | **S3-compatible (MinIO)** | Screenshots/snapshots. Local FS adapter for dev. |
| LLM | **Anthropic Claude (Opus/Sonnet)** via port | Reasoning + semantic diff; vendor-swappable. |
| Image diff | **Pillow + scikit-image / ODiff** | Perceptual visual diffing. |
| Logging | **structlog** | Structured, JSON-capable logs. |
| Tracing/metrics | **OpenTelemetry** | Distributed tracing across the loop. |
| Testing | **pytest + pytest-asyncio + hypothesis** | Unit/contract/property/e2e. |
| Task queue (scale) | **Arq / Celery / Temporal** | Parallel sessions; resumable workflows. |
| Lint/format/type | **ruff + mypy (strict)** | Enforced quality gates. |

**LLM abstraction note:** all model access goes through `ReasonerPort`. Model IDs, prompts, and
providers are configuration. The default reasoning model is Claude (Opus 4.x / Sonnet), selected
per task tier (cheap model for element ranking, stronger model for planning/semantic diff).

---

## 7. Dependency Graph

Arrows mean **"depends on / points to."** All arrows converge inward on `domain`.

```
        cli ─────────┐
        dashboard ───┤
        (schedulers) ┤
                     ▼
               application ───────────────► domain ◄───────────────┐
                     │                        ▲                     │
                     │                        │ (ports)             │
        ┌────────────┼────────────┬───────────┼──────────┬──────────┤
        ▼            ▼            ▼            ▼          ▼          ▼
     browser      crawler      explorer     planner   comparator  reporter
        │            │            │            │          │          │
        └────────────┴──────┬─────┴────────────┴──────────┴──────────┘
                            ▼
                         memory ──► (Postgres / pgvector / S3)
                            │
                   plugins  ├─ extend ─► planner, comparator, reporter, browser
                            ▼
                  utils / models / config  (leaf, depended-on by all layers)
```

**Rules enforced (import-linter in CI):**
- `domain` imports **nothing** from other MirrorMind layers (no adapters, no vendors).
- Adapters (`browser`, `memory`, `comparator`, ...) may import `domain` + `models`/`utils` only.
- `application` imports `domain` ports; **never** concrete adapters (DI injects them).
- Interface layers (`cli`, `dashboard`) depend on `application`, never reach into adapters.
- `utils`, `models`, `config` are **leaves** — no MirrorMind app imports upward from them.

---

## 8. Suggested Python Libraries (by area)

- **Browser & capture:** `playwright`, `Pillow`, `scikit-image`, `beautifulsoup4`/`lxml`,
  `axe-core` (via injected script) for a11y.
- **Reasoning/LLM:** `anthropic`, `instructor`/native structured output, `tenacity` (retries),
  `tiktoken`-equivalent token accounting.
- **Core/typing:** `pydantic`, `pydantic-settings`, `attrs` (if preferred for VOs), `typing-extensions`.
- **Async/concurrency:** `anyio`, `aiofiles`, `aiolimiter`.
- **Persistence:** `sqlalchemy[asyncio]`, `alembic`, `asyncpg`, `pgvector`, `boto3`/`aioboto3` (S3).
- **Vector/semantic:** `pgvector` → `qdrant-client`; `sentence-transformers` (local embeddings).
- **CLI/API/UI:** `typer`, `rich`, `fastapi`, `uvicorn`, `websockets`, `jinja2` (report templates).
- **Plugins/DI:** `pluggy`, `dependency-injector`.
- **Observability:** `structlog`, `opentelemetry-sdk`, `opentelemetry-instrumentation`.
- **Testing/quality:** `pytest`, `pytest-asyncio`, `hypothesis`, `pytest-playwright`,
  `respx`/`vcrpy` (record LLM/HTTP), `ruff`, `mypy`, `import-linter`, `coverage`.
- **Config/CI:** `dynaconf` or custom loader, `pre-commit`.

---

## 9. Development Roadmap

Phased, each phase delivering a working slice (walking-skeleton first).

> **Decision (v1): correctness before scale.** Phases 0–4 deliver a fully correct *single*
> dual-driver session end to end before any parallelism. The task queue and parallel sessions are
> deliberately held to Phase 6 — behind `MemoryPort` and the Orchestrator's session boundary — so
> introducing them later is an adapter addition, not a re-architecture.

**Phase 0 — Foundations (walking skeleton)**
- Repo scaffold, `pyproject`, tooling (ruff/mypy/pytest/import-linter), CI.
- Define `domain` entities + all **ports**. DI container. Config loader. Structured logging.
- Contract-test harness for ports (adapters must pass).

**Phase 1 — Single-app perception**
- `browser` adapter (Playwright): navigate, capture DOM/a11y/screenshot/network.
- `explorer`: PageModel + state fingerprint. `crawler`: frontier + app graph for ONE app.
- CLI `run --single` producing a state map.

**Phase 2 — Dual-driver parity core**
- `ParitySession` (two `AppSession`s in lockstep).
- `comparator`: UI + DOM diff dimensions + declarative scoring rules.
- `reporter`: basic Markdown/JSON report with evidence. First real parity report.

**Phase 3 — Reasoning & planning**
- `ReasonerPort` + Claude adapter with schema-validated output + heuristic fallback.
- `planner` strategies (exploratory + workflow-driven). Element ranking.
- Behavior + content diff dimensions (semantic-tolerant).

**Phase 4 — Memory & learning**
- `memory`: RunStore (Postgres), artifacts (S3/MinIO), VectorIndex (pgvector).
- Dedup against memory; learn from confirmed bugs / false positives.
- `replay` command (deterministic re-run from stored session).

**Phase 5 — Dashboard & human-in-the-loop**
- FastAPI + WebSocket live run streaming, screenshot feed.
- Triage UI feeding confirmations back into memory.

**Phase 6 — Plugin ecosystem & scale**
- `pluggy` hookspecs stabilized; auth-flow, custom-diff, custom-reporter plugins.
- Parallel sessions via task queue (Arq/Temporal); resumable long runs.
- Docs: plugin guide, ADRs, runbook. Open-source hardening.

**Phase 7 — Autonomy hardening**
- Coverage-driven goal selection, self-tuning diff thresholds from feedback.
- Regression mode (compare against remembered baselines).
- Minimize human intervention; SLA on false-positive rate.

---

## 10. Cross-Cutting Concerns

- **Determinism:** freeze time/animations/locale/viewport; normalize dynamic content before diff.
- **Idempotency & resumability:** every step persisted; sessions replayable from memory.
- **Security:** secrets via env/secret manager; credential plugins for auth; no secrets in logs/reports.
- **Observability:** trace every loop iteration; correlate logs/artifacts by session + step IDs.
- **Cost control:** tiered LLM usage, caching of reasoning on identical fingerprints, budgets per run.
- **Failure isolation:** an adapter or LLM failure degrades gracefully (heuristic fallback), never crashes the loop.

---

*Architecture is design-only. No implementation code is included by intent. Each decision here
should graduate into an ADR under `docs/adr/` before it is built.*
