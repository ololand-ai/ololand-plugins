---
description: Draft an in-session skeptical IC memo with one bounded Monte Carlo run (default), or create and iterate persisted blueprint-driven IC Memo Studio revisions (--blueprint <slug>) with Copy-on-Write section editing, redlines, and full-document verification. Refuses stale public records, unbound simulations, and MCP archival locks.
---

# Skeptical IC Memo & Memo Studio

Two explicit modes — pick one based on whether `--blueprint <slug>` (or iterative persisted-revision work) is requested:

1. **Skeptical In-Session Mode (default, no `--blueprint`)** — Produces an unpersisted, IC-defensible draft from explicit tile reads + web fetches + one bounded Monte Carlo run, with every dollar figure cited and every engine output framed as `[finding]` or `[gap]`.
2. **Persisted Studio Revision Mode (`--blueprint <slug>` or iterative revision)** — Uses OloLand's Copy-on-Write IC Memo Studio MCP tools (`list_memo_blueprints`, `create_memo_revision`, `list_memo_revisions`, `fork_memo_revision`, `edit_memo_section`, `regenerate_memo_section`, `get_memo_revision_diff`, `verify_memo_revision`) to create, edit, redline, and verify persisted publication-bound revisions without calling Monte Carlo.

`run_due_diligence` is extraction-only and does not produce a memo. The deprecated `generate_investment_memo` bypasses the public-facts freshness precondition; use this command instead.

## Usage

```
/ic-memo-skeptical <deal_id>
/ic-memo-skeptical <deal_id> --blueprint <slug>
```

## Arguments

- `deal_id` (required) — Target deal ID (public ticker/CIK or private; public-facts gate fires when applicable).
- `--blueprint <slug>` (optional) — Switches to **Persisted Studio Revision Mode** using a system preset (`pre_loi_screening`, `lbo_control_final`, `credit_coinvest_final`, `platform_addon_final`, `cre_credit`) or firm custom blueprint slug from `list_memo_blueprints`.

## Persisted Studio Revision Mode (`--blueprint <slug>` or iterative revision)

Use this mode ONLY when the user supplies `--blueprint <slug>` or explicitly asks to create, fork, edit, regenerate, diff, or verify a persisted IC Memo Studio revision. Do **not** run `run_monte_carlo_simulation` in this mode. Branch strictly by requested operation:

- **Create a new revision (ONLY when `--blueprint <slug>` or creation is requested)**:
  1. Call `list_memo_blueprints` (optionally filtered by `deal_archetype`) and `get_deal(deal_id)`. If `ticker` or `cik` is set, call `fetch_public_deal_facts(deal_id)` first (`web_facts_required=True` enforces a 24h freshness check on public targets; pass `web_facts_required=False` only for private targets).
  2. Call `create_memo_revision(deal_id, blueprint_id=<id_or_slug>, sections=..., steering=..., framing=..., inherit_locked_from_memo_id=...)`. Poll `check_task_status(task_id)` until complete (`investment_memo` status-only family), then call `list_memo_revisions(deal_id)` to read the new revision `id`, `version`, `draft_state`, and `verifier_staleness`.
- **Operate on an existing revision (fork, edit, regenerate, diff, or verify)**:
  1. Do **not** call `create_memo_revision`. Call `list_memo_revisions(deal_id)` first to resolve the target revision `id` (and `compare_to` if diffing), `draft_state`, `verifier_staleness`, and `updated_at`.
  2. Never mutate a `locked_ic` or `superseded` revision — call `fork_memo_revision(deal_id, memo_id)` first to create an editable `working_draft` child revision.
  3. Run only the requested operation: `edit_memo_section(deal_id, memo_id, section_key, content, expected_updated_at=..., lock_section=...)`, `regenerate_memo_section(deal_id, memo_id, section_key, guidance=...)`, `get_memo_revision_diff(deal_id, memo_id, compare_to=...)` (returns structural section counts over MCP; prose redlines stay in-app at `view_url`), or `verify_memo_revision(deal_id, memo_id)`.
- **Verification before IC review**: After edits or regenerations (whenever `verifier_staleness != "clean"`), run `verify_memo_revision(deal_id, memo_id)` (`max_chars=None`). Clean revisions promote to `ready_for_ic`. A `dirty_needs_reverify` or `blocked` revision is not IC-ready; say so when presenting it.
- **Locking and approval happen in the OloLand app**: Archival IC locking and approval (`lock_ic_memo`, `approve_ic_package`) fail closed over MCP, so a call from here returns an error. Direct the partner to `https://app.ololand.ai/deals/{deal_id}/investment-memo` (or verbatim `view_url`) to review full prose/redlines and lock in the OloLand app.

## Bounded Monte Carlo authority (Skeptical In-Session Mode only)

The user's explicit invocation of, or unambiguous request to run, `/ic-memo-skeptical <deal_id>` (without `--blueprint`) authorizes exactly one `run_monte_carlo_simulation(deal_id, n_simulations=10000, seed=42)` call in Step 4 for that deal. It does not authorize any other valuation engine, war-game, different deal, retry, or later/background run. Automatic routing to this command or a generic request for memo commentary does not grant this authority. If the call fails or returns no `simulation_id`, record Monte Carlo as a `[gap]` and stop before drafting. If it succeeds, only the exact response carrying that new `simulation_id` may be used in the in-session draft. **Never call `compose_ic_memo` from Skeptical In-Session Mode:** that tool has no simulation-binding or MC-exclusion parameter and could reuse an older persisted simulation even after a successful new run. Never infer, substitute, or reuse a prior simulation identity.

## Skeptical In-Session Orchestration (required when `--blueprint` is omitted)

Execute in order; log every step and surface gaps as diligence asks rather than papering over them.

### Step 1 — Ground the deal record

1. Call `get_deal` to read stored Deal.value, Deal.stage, ticker, and CIK.
2. **If ticker or CIK is set**, immediately call `fetch_public_deal_facts(deal_id)`.
3. When `staleness.is_stale` is `true`, surface a banner ABOVE the executive summary quoting the announcement date and source URL; do not treat stored EV/stage as authoritative.

### Step 2 — Build the financial spine from tiles (never `run_due_diligence`)

Call each tile individually and frame skeptically:

- `export_deal_dossier(deal_id)` — financial snapshot, comps, precedents, metadata; name any non-empty `failed_sources` as gaps.
- `get_dcf_valuation(deal_id)` — DCF EV, equity value, WACC, terminal growth; state perpetuity vs exit-multiple basis.
- `render_risk_matrix_tile(deal_id)` and `get_deal_indicators(deal_id)` — ranked risk clusters (67 categories / 311 factors) and deal health score (do not paste raw counts).
- `analyze_forensic_qoe(deal_id)` — Beneish, Benford, EBITDA bridge, lapping; classify each primitive as `[finding]` or `[gap]` (`insufficient_data`, `insufficient_sample`, `not_reliable`, `unavailable`, `not_computed`).
- `find_similar_deals(deal_id)` — institutional memory; if `status: "no_usable_corpus"`, state explicitly and never fabricate a cohort.

### Step 3 — Web-fetch the current public record

For deals with a ticker (skip for private deals):
- Fetch the latest 10-K, latest earnings release, and (if `inferred_stage == "announced"`) transaction press release from SEC EDGAR or IR.
- Cross-check dossier `revenue`, `ebitda`, `net_debt`, and `cash` against the filing; flag discrepancies >2% as reconciliation gaps.

### Step 4 — Run the one authorized Monte Carlo strictly as a diligence prompt

- Under the bounded authority above, call `run_monte_carlo_simulation(deal_id, n_simulations=10000, seed=42)` exactly once. Require a non-empty `simulation_id` in that exact response before using any Monte Carlo value, and log it in Step 6. When `assumption_provenance` shows `default_used` true on 2+ of `revenue_growth` / `ebitda_margin` / `wacc` / `terminal_growth`, treat output as **sensitivity analysis ONLY** (appendix-only; no mean/median/P5/P95/VaR/CVaR in main body; caveat default priors). If the call fails or returns no `simulation_id`, record the `[gap]` statement, **stop before Step 5 and report that governed memo drafting is unavailable because the run cannot be bound**. Do not retry or reuse any older simulation.
- DO NOT invoke `run_war_game_simulation` unless explicitly requested (its robustness score is a 35/35/30 composite, not a probability).

### Step 5 — Draft directly from collected outputs

Author the in-session draft strictly from Steps 1–4 and Step 3 filings. Do not call `compose_ic_memo`, `generate_investment_memo`, or `create_memo_revision` in Skeptical In-Session Mode (they cannot bind the Step 4 `simulation_id`). This deliverable is an explicitly **non-persisted draft**, not a canonical IC package.

Verify before presenting:
1. Executive Summary opens with the staleness banner when `staleness.is_stale` was `true`.
2. Recommendation opens with exact `Pass:` / `Needs More Data:` / `Conditional Go:` / `Go:`.
3. Every headline dollar figure carries a `[source: X]` suffix; count uncited figures yourself.
4. Every Condition Precedent cites the engine signal that drove it (no generic boilerplate).
5. Default-heavy MC numerics stay appendix-only and match the Step 4 `simulation_id`.

Correct or surface any failure — never paper over it.

### Step 5.5 — Mandatory atomic-claim verification before FINAL

Before presenting as FINAL, call `run_atomic_verifiers(deal_id, text=<memo body>)` and read `gate_passed` and `blocking_failures`:
- `gate_passed: true` → proceed to hand-off.
- `gate_passed: false` → never label FINAL; fix unsupported figures or deliver as **DRAFT** with `blocking_failures` verbatim.

### Step 6 — Hand off

Output the draft + skeptic's audit log:
- Freshness (`fetch_public_deal_facts` timestamp & verdict) and Step 3 filing reconciliations.
- Forensic `[gap]` primitives requiring data pulls before bid commitment.
- Monte Carlo lineage: exact Step 4 `simulation_id` and appendix-only status.
- Citation audit: uncited dollar-figure count (target: 0).
- Verification: `run_atomic_verifiers` `gate_passed` + `blocking_failures` count (target: `true`, 0).
- Derived gating conditions by source class (forensic / reconciler / assumption / judgment).

## Why this command exists

Single-shot legacy memo prompts shipped stale EV/stage, contradictory default-prior Monte Carlo numerics, invented verdict strings, and boilerplate conditions precedent. Do not route a memo request to `/dd-analyze`: that command is extraction-only and does not produce an investment memo.

## URL Conventions (STRICT)

- Domain is `app.ololand.ai`. Not `.com`. Not any other TLD.
- Deal summary: `https://app.ololand.ai/deals/{deal_id}/summary`
- Investment Memo Studio: `https://app.ololand.ai/deals/{deal_id}/investment-memo`
- Risks view: `https://app.ololand.ai/deals/{deal_id}/risks`
- Valuations: `https://app.ololand.ai/deals/{deal_id}/valuations`
- IC package: `https://app.ololand.ai/deals/{deal_id}/ic-package`

When a tool response includes a `view_url`, render verbatim — never construct a URL the tool didn't return.
