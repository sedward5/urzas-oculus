# Architecture Decision Records

## ADR-001: Native macOS application

**Status:** Accepted

Urza's Oculus is a native macOS companion application. Swift and SwiftUI
provide the application foundation, with ScreenCaptureKit and Vision
used for local capture and recognition.

## ADR-002: Local deterministic processing

**Status:** Accepted

The core workflow must not depend on runtime AI inference, cloud
inference, paid APIs, or a server.

The same draft state and data versions should produce repeatable
recommendations.

## ADR-003: Draft history is authoritative

**Status:** Accepted

Draft state is reconstructed from explicit draft events and user
corrections. Recognition is an input to the state machine, not the
authority on what the player selected.

## ADR-004: Validate capture before building dependent systems

**Status:** Accepted

ScreenCaptureKit compatibility with the iPhone Mirroring window is a
critical technical risk. Validate capture quality and permissions before
investing heavily in OCR, recognition, and scoring.

## ADR-005: Append-only draft events and deterministic replay

**Status:** Accepted

Draft history is an append-only sequence of typed events. The current
draft state is a deterministic projection of those events. A correction
is recorded as a new event that references the original pick event;
historical events are not rewritten.

A pack observation records the candidates at a specific pack/pick
position. A player pick must reference that observation and select one
of its candidates. Recognition is not connected directly to this
foundation; upstream code must explicitly submit observations, and the
player's selection remains a separate event.

The reducer validates event ordering and references. It does not assume
a fixed booster size or format-specific pack length. This keeps the
foundation suitable for multiple draft formats while enforcing that a
new observation cannot replace an unresolved pick.

Consequences:
- State can be reconstructed and audited by replaying history.
- Failed events do not partially mutate the engine.
- User corrections preserve the original record and their own reason.
- Persistence and recognition integration remain separate future work.

## ADR-006: SQLite reference store with source snapshots

**Status:** Accepted

Scryfall printing records and 17Lands performance observations are stored
in a local SQLite database. Scryfall ID, Oracle ID, and Arena ID remain
distinct. 17Lands observations are scoped to set, event type, user group,
color filter, and dataset snapshot.

Imported records preserve source attribution and snapshot metadata.
A 17Lands metric links to a Scryfall printing only when the card name maps
unambiguously within the requested set. Arena ID lookups likewise expose
ambiguity rather than choosing an arbitrary printing.

Reference data is updated explicitly. Draft recommendations never depend
on a live Scryfall or 17Lands request.


## ADR-007: One shared recommendation implementation

**Status:** Accepted

All recommendation domain logic lives in one platform-independent Swift
core. The macOS app and headless CI invoke the same evaluator. CI may publish
versioned static artifacts, and the web app may present those artifacts, but
neither delivery surface may maintain its own normalization, scoring, or
ranking implementation.

The evaluator is deterministic and accepts explicit data, readiness, and
versioned scoring configuration. Adapters acquire inputs and distribute
outputs; they do not duplicate recommendation rules.

Consequences:
- The macOS app and web experience cannot drift through separate scoring code.
- CI and local app results can be compared using the same evaluator version.
- Browser-side evaluation is not introduced unless a future requirement
  justifies compiling the shared core for that environment.


## ADR-008: Draft cockpit interaction model

**Status:** Accepted product direction; implementation pending

The primary draft workspace presents three coordinated views: the current pack, the evolving drafted pool/deck, and strategic context. The current pack is the primary focus during a pick. Deck composition and strategy remain visible as supporting context.

Before joining a draft, the player selects event type and set in Oculus. Sets are ordered by release date, newest first. Oculus checks local data freshness/readiness and may present reviewed set archetypes as an optional briefing. Oculus does not launch or control Arena.

Pack recognition accumulates observations across scrolling. Unresolved card slots remain visible and are not guessed. The player explicitly confirms a pick; confirmed picks enter the append-only draft history and update the drafted pool. Prior packs remain inspectable and can be updated with wheel observations. The interface must not infer that a card was picked by another drafter merely because it is absent from a later observation.

The deck view summarizes drafted cards, colors, mana curve, and creature/noncreature counts. Future strategic guidance may identify archetype direction, table openness, and splash considerations, but must explain evidence and uncertainty. These strategic capabilities are not present in the current standalone GIH WR evaluator.

Consequences:
- Recognition, confirmed selection, and Arena state observation remain separate.
- The event log remains authoritative; the UI displays projections of it.
- Dataset snapshots and scoring configuration are pinned to a draft session.
- The detailed UX specification is maintained in docs/DRAFT_COCKPIT_UX.md.
- This ADR defines product behavior, not a claim that the interface is implemented.


## ADR-009: Separate reviewed archetype taxonomy from article extraction

**Status:** Accepted

Published archetype taxonomy is maintained as a small, explicit reviewed data file,
separate from scraped article headings. Wizards overview images are the source for
archetype names, color identities, and concise strategy summaries. The acquisition
script preserves article provenance, image evidence, and unassigned card references,
but its heading extraction is diagnostic only and cannot add taxonomy entries.

Tarkir: Dragonstorm intentionally has two overlapping dimensions: five three-color
clans and five secondary two-color themes. These entries must retain distinct
archetype types rather than being collapsed into ten mutually exclusive decks.

Signpost and supporting-card associations remain unassigned until article context
and card identities are manually reviewed. Published design intent is contextual
metadata, not evidence of player valuation, archetype performance, or lane openness.
The catalog does not change recommendation scoring.

Consequences:
- False-positive article headings cannot pollute the reviewed taxonomy.
- Image-only archetypes can be represented without OCR or fragile heading heuristics.
- Taxonomy review status and source provenance are explicit.
- Future card associations and performance joins remain separate, auditable steps.


## ADR-010: Versioned card prediction and classification model

**Status:** Accepted

Card understanding is stored separately from card identity and observed performance. A reviewed prediction records multi-label roles, five independent evaluation dimensions, a separate Limited-rate assessment, evidence, confidence, reviewer, and model version.

The five dimensions are baseline power, role value, synergy potential, archetype fit, and context sensitivity. They are ordinal 1–5 assessments with explicit rationale. They are not combined into an aggregate score in v1 because no validated weighting or exchange rate exists between them.

Structural text rules may suggest roles, but suggestions are not reviewed truth. The reviewer confirms or rejects them. "On rate," two-for-one status, and archetype fit require context and cannot be inferred from keyword matches alone.

Predictions are immutable snapshots. Later pick/game observations, including permitted 17Lands public datasets, are stored separately and compared against the original prediction. A new rubric or correction creates a new version rather than rewriting historical assessments.

The shared Swift core owns the evaluator and deterministic suggestions. The local batch executable is an adapter; the website may display published artifacts but cannot reimplement classification or evaluation.


## ADR-012: Deterministic Limited prediction and closed learning loop

**Status:** Accepted

Oculus will build a deterministic, versioned Limited prediction model that can run without 17Lands performance data. 17Lands public bulk datasets are subsequent observations used to evaluate predictions, not inputs to the original pre-release prediction. Prediction snapshots are immutable; later observations never overwrite them.

Human and LLM analysis may identify errors, propose features, and explain outliers, but only explicit deterministic code/configuration changes alter model output. Every accepted change receives a new model version and is replayed across historical sets. Historical predictions are labeled retrospective and constrained by an explicit source cutoff; no future-data leakage is permitted.

Outcome metrics remain distinct (pick behavior, play rate, game performance, and contextual metrics). The system reports scope, sample size, coverage, and missingness rather than collapsing observations into a single grade. Rarity is metadata only and is prohibited from prediction and pick-preference logic.

A static, unlinked `/ops` page provides read-only inventory and workflow status. It is not an access-control boundary; GitHub remains authoritative for authenticated workflow execution and writes.


## ADR-013: Global typed detections are the source of functional role evidence

**Status:** Accepted

The shared global detection registry defines deterministic reusable card-function selectors. Functional Limited roles are represented as one detection type per role family: removal, card advantage, ramp, fixing, evasion, finisher, sweeper, and recursion. Each role may have multiple independent detectors. A card may match multiple detectors within one role and multiple distinct roles.

Predictive role value counts distinct matched role families, not the number of matching detector rules. Every match remains available as evidence in the predictive artifact. The shared Swift core evaluates the registry; Python builds inspection/catalog artifacts but does not implement predictive scoring.

Archetype synergy remains a separate relationship layer. Archetype policy signals reference global detectors and assign contextual `enabler`, `payoff`, `bridge`, or `support` relationships, points, and rationales. These archetype relationship roles are not functional Limited roles. Global role detectors may be reused in archetype policies when strategically justified, but no automatic synergy points are awarded merely because a functional role matches.

The transition intentionally updates predictive scores immediately. Public methodology content is not part of this implementation PR; it will be revised alongside the next scoring-methodology release. No staged rollout is required while the project has no users.

Consequences: the registry is the canonical source of role detection logic; multiple detectors improve evidence coverage without inflating role value; Swift remains the only predictive scoring implementation; reviewed TRK, SOS, and TLA policies and review flags are preserved.


## ADR-014: Downside detections are inspectable metadata, not current scoring inputs

**Status:** Accepted

The global detection registry may classify cards with the `downside` detection type. These reusable selectors identify required additional casting costs and direct drawbacks such as restrictions, recurring maintenance, or resource payments. Matches are published by draft format in the Global Detections catalog so reviewers can inspect the cards and refine detector coverage.

Downside is deliberately not a functional role and does not contribute to predictive role value or any other current scoring dimension. The shared functional-role evaluator ignores downside entries. Any future scoring use must be introduced through an explicit model-version change and evaluated against historical sets; the presence of a match alone is not a scoring adjustment.

Consequences:
- Required costs and drawbacks are visible as evidence without being mistaken for synergy or functional roles.
- Targ Wrangler's required sacrifice cost can be reviewed even when sacrifice synergy exists.
- The website catalog may match downside entries, but it does not implement or duplicate scoring.
