# Architecture

Owner: Avila. Kept current as components land; "status" shows what exists today.

## Data flow

```mermaid
flowchart LR
  U[Streamlit UI] -->|question + session| API[FastAPI backend<br/>auth · roles · state]
  API --> G[Glossary &<br/>clarification]
  G -->|ambiguous| U
  G --> SL[Schema linking]
  SL --> LLM[LLM SQL planner<br/>provider adapter]
  LLM --> V[sqlglot validator<br/>allowlist · 1 statement]
  V -->|rejected| LOG[(Ops log)]
  V --> EX[Read-only executor<br/>mode=ro · rows · timeout]
  EX --> DB[(Source SQLite<br/>read-only)]
  EX --> PD[pandas calcs<br/>+ Plotly chart]
  PD --> EXP[LLM explanation<br/>with evidence refs]
  EXP --> VER[Numeric verifier]
  VER --> U
  API --> ST[(App state DB<br/>users · reports · logs)]
```

The LLM never does arithmetic and never touches a writable database. Every number shown to the user comes from the executor or a pandas formula, and the verifier checks the explanation against those numbers before display.

## Baseline (for comparison)

```mermaid
flowchart LR
  Q[Question] --> L1[LLM: schema + question → SQL]
  L1 --> EX[Read-only executor]
  EX --> L2[LLM: rows → answer]
  L2 --> A[Answer]
```

## Components

| Component | Module | Owner | Status |
|---|---|---|---|
| Read-only executor | `src/veriquery/db/executor.py` | Goutham | Done |
| Schema inspector | `src/veriquery/db/schema.py` | Manideep | Done |
| Config | `src/veriquery/config.py` | Manideep | Done |
| LLM provider adapter | `src/veriquery/llm/provider.py` | Manideep | Done |
| LLM-only baseline | `src/veriquery/llm/baseline.py` | Manideep | Done |
| Streamlit UI | `src/veriquery/ui/app.py` | Avila | Schema browser + baseline demo |
| SQL validator | `src/veriquery/validator/` | Goutham | Week 2 |
| FastAPI backend | `src/veriquery/api/` | Goutham | Week 3 |
| Glossary, schema linking, verifier | `src/veriquery/llm/` | Manideep | Week 3 |

## Storage

- **Source databases** (Chinook, second DB): opened read-only, never modified.
- **App state DB** (`data/app_state.sqlite`): users, conversations, saved reports, query logs. The only writable database.
- **Recordings** (`eval/recordings/`): saved model replies for reproducible, zero-cost test runs.
