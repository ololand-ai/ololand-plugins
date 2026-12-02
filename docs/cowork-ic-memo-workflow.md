# Claude Cowork IC Memo Workflow with OloLand

Canonical recommendation for running an end-to-end investment committee memo workflow in Claude Cowork (or Claude Code), and where each OloLand plugin fits.

## Plugins to install

From the OloLand marketplace (`ololand-ai/ololand-plugins`):

- **`ololand-dd`** v1.6.1 — core diligence + middle-office assumption controls + IC approval gate
- **`ololand-forensic-qoe`** v0.2.0 — Pre-LOI Forensic Screen and Full QoE
- **`ololand-compliance-hooks`** v0.2.0 — MNPI guard, citation enforcer, audit log, tier-capacity warning, evidence-quality warning (drops into Anthropic's empty `hooks/` scaffold)

Optional shells: Anthropic's `private-equity`, `investment-banking`, `financial-analysis` natives for template scaffolding.

---

## End-to-end workflow

### Phase 0 — Setup (one-time)

- Install plugins from `ololand-ai/ololand-plugins` marketplace. Three surfaces, same three plugins:
  - **Claude Cowork** (Desktop UI) — Customize → Plugins → Add marketplace → paste `ololand-ai/ololand-plugins` → install all three
  - **Claude Code** (CLI) — `claude plugin marketplace add ololand-ai/ololand-plugins` then `claude plugin install ololand-dd ololand-forensic-qoe ololand-compliance-hooks`
  - **Codex CLI** — see [`codex-install.md`](./codex-install.md) for the full sequence (env var + marketplace add + `~/.codex/config.toml` enable + `codex mcp add`)
- Connect data sources via Cowork's MCP catalog (per-phase recommendations below)

### Phase 1 — Target intake + market context

Goal: form the initial deal hypothesis with sourcing data and an industry frame.

| Tool | Role |
|---|---|
| PitchBook Premium / CB Insights | M&A transaction comps, sponsor activity, target deal history |
| IBISWorld / S&P Global / LSEG | Industry sizing, growth rates, structure, regulatory backdrop |
| ZoomInfo / D&B | Org structure, key contacts, signal data |
| **ololand-dd: `resolve_company`** | Disambiguate target name → canonical entity ID |
| **ololand-dd: `research_market`** | Market context blended with target-specific search |
| **ololand-dd: `deep_market_research`** | Extended web research + structured synthesis |
| **ololand-dd: `search_targets`** | OloLand's M&A target database for similar companies |
| **ololand-dd: `search_ma_deals`** | Precedent transaction lookup |

### Phase 2 — Document ingest (OloLand IS the pipeline)

Goal: turn a raw VDR — sometimes thousands of documents — into structured, source-attributed, query-able intelligence.

**This is where OloLand's depth shows.** Competing AI tools handle per-document Q&A. OloLand handles corpus-scale ingest with structured extraction.

**OloLand's ingest pipeline:**

- `upload_deal_document` — single-doc upload (PDF, XLSX, DOCX, etc., via URL or base64)
- `run_due_diligence` — dispatches the bounded extraction pipeline (financial snapshot, five-dimension risk extraction, and target-only commercial findings)
- `list_deal_documents` — VDR index
- `search_deal_documents` — hybrid dense + sparse → RRF fusion → Cohere rerank

**Capabilities competing tools lack:**

- **Table-aware chunking** — financial-statement tables aren't naively split mid-cell
- **Source-backed evidence and risk provenance** attached to extraction outputs. Cross-document reconciliation is a separate explicit tool/workflow; the bounded dispatch does not claim to complete it.
- **Structured risk extraction** against the risk taxonomy (67 categories / 311 risk factors), with each finding tied to its source
- **Per-extraction provenance attached:** `evidence_strength`, `source_excerpt`, `file_name`, page references — populates the evidence pack the IC approval gate later reads

**Source connectors that FEED OloLand's pipeline (these are inputs, not the pipeline):**

- **Egnyte** — sponsor VDR access
- **Google Drive / SharePoint** — supplementary management decks, side letters
- **Daloopa / Aiera** — SEC filings + earnings transcripts as pre-normalized inputs

### Phase 3 — Financial extraction + valuation models

Goal: build defensible valuations grounded in extracted financials.

| Tool | Role |
|---|---|
| Daloopa / Aiera | Pre-normalized public-company line items + transcript signal |
| FactSet / LSEG / FMP | Comps, precedent transactions, macro |
| **ololand-dd: `get_financial_snapshot`** | Extracted financial snapshot with returned source/provenance fields |
| **ololand-dd: `get_dcf_valuation`** | Deterministic DCF with sensitivity tables |
| **ololand-dd: `run_monte_carlo_simulation`** | Write-like stochastic DCF with **per-parameter `assumption_provenance`**. This generic phase does not authorize a run: use an explicit `/valuation <deal_id> run monte-carlo` or a named workflow whose visible contract grants one bounded call. |
| **ololand-dd: `analyze_unit_economics`** | LTV/CAC, cohort retention, ARR mechanics |

**Critical rules from `dd-analyst` agent:** Tool availability and automatic skill/agent routing are not execution authority. In DD Analyst Full DD mode, the user must explicitly select the displayed workflow that includes one bounded Monte Carlo call; other modes remain read-only. Monte Carlo with `default_used=true` on 2+ of {revenue_growth, ebitda_margin, wacc, terminal_growth} is **sensitivity analysis**, not a defended valuation distribution. Don't promote default-heavy MC output into the IC narrative.

### Phase 4 — Forensic QoE + risk

Goal: catch earnings-quality red flags and surface the risk register (67 categories / 311 tracked risk factors) with evidence-graded probabilities.

| Tool | Role |
|---|---|
| **ololand-forensic-qoe** | Beneish M-Score, Benford's Law, EBITDA bridge, journal-entry testing, lapping detection, and `/legal-risk` for sourced covenant, cross-default, and MAC/MAE clause analysis. **The Pre-LOI Forensic Screen** and Full QoE are included in OloLand Pro and above, with no per-deal price |
| **ololand-dd: `get_deal_risks`** | risk taxonomy (67 categories / 311 risk factors) with `probability_source` / `probability_confidence` / `probability_rendering` (qualitative vs numeric) |
| **ololand-dd: `get_evidence_links`** | Risk → source document mapping |
| **ololand-dd: `analyze_forensic_qoe`** | Aggregated forensic findings tile |
| Moody's / D&B Risk Analytics | External credit signal (optional) |

**Probability discipline rule:** when `get_deal_risks` returns `probability_rendering == "qualitative"`, render Low/Medium/High — never as a percentage. The number is a severity proxy, not a source-supported probability.

### Phase 5 — Memo drafting + IC approval gate

Goal: produce an IC memo that defends every $-figure and survives the approval gate.

**This is where OloLand's middle-office layer is non-substitutable.**

**Pre-IC workflow (the `dd-analyst` agent's default before memo generation):**

1. **`get_assumption_control_summary(deal_id)`** — if `ic_blocked` is true, do NOT proceed to memo generation. Walk blockers and either resolve via `set_assumption_status` or flag for the analyst.
2. **`get_assumption_evidence_pack(deal_id)`** — inspect `quality_flags`. Any high/critical with `evidence_strength == "none"` will be blocked server-side (tier-2 blocker). Weak/partial high-priority surfaces as a warning in the memo narrative.
3. **`get_ic_package(deal_id)`** — read `approval_evidence_snapshot.warnings` and pre-empt them in the memo.

Then author, redline, and verify persisted revisions in the IC Memo Studio (or use `/ic-memo-skeptical <deal_id>` for an unpersisted in-session skeptical draft with one bounded Monte Carlo run):

- **`list_memo_blueprints`** — inspect system presets (`pre_loi_screening`, `lbo_control_final`, `credit_coinvest_final`, `platform_addon_final`, `cre_credit`) and firm custom blueprints
- **`create_memo_revision`** — generate a blueprint-driven, publication-bound revision (poll `check_task_status`, then `list_memo_revisions`)
- **`fork_memo_revision`**, **`edit_memo_section`**, **`regenerate_memo_section`**, **`get_memo_revision_diff`** — Copy-on-Write section editing, targeted AI rewrites, and revision redlines
- **`verify_memo_revision`** — mandatory full-document section-scoped verifier gate (`max_chars=None`) promoting clean drafts to `ready_for_ic`
- **Human-only lock & approval** — `lock_ic_memo` and `approve_ic_package` fail closed over MCP; partners lock and approve in the OloLand app (`/deals/{deal_id}/investment-memo` or `/deals/{deal_id}/ic-package`)
- **`generate_cim`** — sell-side CIM if needed (14 sections)
- **`export_deal_dossier`** — consolidated export

| Plugin Surface | Role |
|---|---|
| **ololand-dd: `/assumption-controls <deal_id>`** | Interactive ledger review + status transitions |
| **ololand-dd: `/ic-approve-readiness <deal_id>`** | Two-tier blocker pre-flight + warnings + snapshot summary |
| **ololand-dd: `/dd-analyze <deal_id>`** | Bounded deal extraction, risk analysis, and financial-snapshot pipeline; reconciliation and fresh model runs require separate explicit actions |
| Notion | Collaborative memo drafting + circulation |
| Docusign | IC sign-off (optional) |

### Phase 6 — Compliance + audit (cross-cutting)

**`ololand-compliance-hooks` v0.2.0** runs across every phase as PreToolUse / PostToolUse / SessionStart hooks:

| Hook | When | Purpose |
|---|---|---|
| `mnpi_guard.sh` | PreToolUse on Bash/Write/Edit | Block writes/commands that touch MNPI markers |
| `citation_enforcer.sh` | PostToolUse on memo/CIM/dossier + Write/Edit | Flag unsourced $-amounts, percentages, multiples |
| `audit_log.sh` | Pre + Post on `mcp__ololand__*` | Write tool call to local audit trail |
| `tier_capacity_warning.sh` | PostToolUse on `mcp__ololand__*` | Detect `TierCapacityExhausted` platform circuit breaker |
| **`evidence_quality_warning.sh`** *(new v0.2.0)* | PostToolUse on assumption + IC tools | Flag weak/partial high-priority evidence (warning) + unsupported tracked assumptions (tier-2 IC blocker) |
| `session_banner.sh` | SessionStart | Compliance banner on session start |

This plugin populates the **empty `hooks/` scaffold** Anthropic's `private-equity`, `financial-analysis`, `investment-banking`, `equity-research`, and `wealth-management` plugins ship with.

Optional adjuncts:

- **Harvey** — legal review for material risk language
- **Vanta** — security/SOC2 posture for tech deals

---

## Why this stack (vs. Anthropic-natives-only)

Anthropic's native finance plugins ship workflow templates and connectors. They get the analyst to **"draft memo."** They do NOT:

1. Ingest a thousand-doc VDR with structured extraction (per-document Q&A only)
2. Reconcile conflicting numbers across CPA-audited / tax-return / management-model versions with a hard source hierarchy
3. Attach extracted financial values to deterministic DCF / LBO / Monte Carlo engines
4. Emit evidence links with `evidence_strength` classification
5. Enforce server-side IC approval gating based on assumption controls
6. Populate the empty `hooks/` directory with MNPI / citation / audit / evidence-quality enforcement

OloLand adds the **verifier stack** that turns "draft memo" into **"memo that defends every $-figure at IC."**

---

## One-line workflow summary

> **Sourcing data flows in → OloLand ingests + extracts at corpus scale → deterministic engines value the deal → forensic primitives catch red flags → assumption controls gate the IC memo → approval evidence snapshot captures the audit state.**

Every step is verifiable. Every claim is cited. Every assumption is owned. Every approval is auditable.
