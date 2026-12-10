# Archetype synergy policies

## Purpose

An archetype description is not an executable scoring model. The Integrate step must turn the published archetype plan into a deterministic policy that can run against acquired Scryfall card data without an LLM at draft time.

An LLM may research the set, interpret the official guide, draft rules, and explain evidence. The resulting policy is data, not model-generated runtime behavior. Python or Swift evaluates the same selectors deterministically.

This work is a prerequisite for Scoring Model 0.2.0. It does not change the current production scoring model or publish new card metrics.

## Canonical artifacts and schema

The executable policy for a set lives at:

`website/data/archetype-synergy/{SET}.json`

The set artifact uses `schema_version: 2` and `policy_bundle_version: 1.0.0`. Every archetype entry has:

- Stable `archetype_id` matching the reviewed archetype catalog.
- The published strategy basis and human-readable enablers, payoffs, interaction, costs, and modal guidance.
- A `scoring_policy` with executable signals, role caps, score bands, modal handling, cost annotations, and a policy version.
- A `policy_assessment` describing which roles actually exist in the acquired card pool.
- A `watermark_audit` that preserves watermark evidence as a research hint only.

The reviewed archetype catalog is schema version 3. Each reviewed archetype references its executable policy with `synergy_policy_ref` and records `synergy_policy_status`. The app resource copy must remain synchronized with the script catalog.

## Portable selector language

Policies use a deliberately small JSON selector language so the same artifact can be implemented in Python and Swift.

A selector is one of:

```json
{"field":"oracle_text","op":"contains","value":"whenever you cast your second spell"}
{"field":"keywords","op":"contains","value":"Flurry"}
{"field":"mana_value","op":"lte","value":2}
{"all":[{"field":"type_line","op":"contains","value":"creature"},{"field":"power","op":"gte","value":4}]}
{"any":[{"field":"keywords","op":"contains","value":"Renew"},{"field":"oracle_text","op":"contains","value":"leave your graveyard"}]}
```

Supported fields are `oracle_text`, `type_line`, `keywords`, `mana_value`, `power`, and `toughness`. Supported operators are case-insensitive `contains`, `equals`, `gte`, and `lte`. Arrays use exact case-insensitive member matching for `contains`; strings use case-insensitive substring matching.

Do not add arbitrary jq, Python, Swift, regex, or LLM expressions to a policy. If the strategy cannot be expressed in this grammar, propose a small cross-language grammar extension and tests before using it.

### Oracle text normalization

Parenthetical reminder text is removed before selectors run. Reminder text can contain illustrative actions such as a Clue's sacrifice-and-draw ability. That text belongs to the token definition, not to the card's own synergy. Structured Scryfall keywords remain available as their own field.

This is important: a card that creates a Clue is not automatically a sacrifice outlet just because the Clue reminder text says it can be sacrificed.

## Deterministic card evaluation

Each signal contains:

- A stable signal ID.
- A role: `enabler`, `payoff`, `bridge`, or `support`.
- A positive integer weight.
- A selector over Scryfall card data.
- A rationale explaining the specific connection to the archetype plan.

The current policy contract applies these role caps per card:

| Role | Maximum points |
|---|---:|
| Enabler | 2 |
| Payoff | 2 |
| Bridge | 1 |
| Support | 1 |

Matched role points are summed, capped at six, and converted to a 1–5 policy score:

| Total points | Policy score |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 3 |
| 3–4 | 4 |
| 5–6 | 5 |

These are initial policy weights for review, not validated production scoring weights. The policy evaluator returns the matched signal IDs and rationales so we can inspect exactly why a card matched.

The role model is intentional. A card that merely mentions a mechanic is not automatically a payoff. Enablers and payoffs must each match a rule grounded in the archetype's plan. A bridge must connect the relevant resource or action to an explicit benefit.

### Costs and constraints

Cost annotations are diagnostic and have zero score delta. They record things such as sacrifice costs, discard costs, graveyard exile, temporary mana windows, high mana value, and modal choices. They do not automatically subtract points, but they must remain visible for later model calibration.

A cost is not a payoff. A card that sacrifices a land to reduce its cost is not a sacrifice payoff unless its text explicitly rewards the sacrifice event.

### Modal alternatives

When Oracle text has multiple bullet modes, the evaluator obeys the actual choice instruction. Choose One selects one mode; Choose Two selects two; Choose One or More may select multiple. It chooses the strongest legal selection and never combines more modes than the card permits. There is no automatic flexibility bonus in this version.

A future flexibility bonus requires a separately reviewed, deterministic rule that demonstrates distinct modes provide distinct useful functions. Merely having several modes is not enough.

## Watermark research

Watermarks are captured from raw Scryfall printings during policy exploration. They are not part of the scoring selector grammar and have a hard-coded scoring effect of zero.

The acquired catalogs show:

| Set | Cards with watermark | Observed interpretation |
|---|---:|---|
| HOB | 0 | No watermark field in acquired cards |
| ECL | 0 | No watermark field in acquired cards |
| TDM | 117 | Five clan marks align directly with the five clan archetypes |
| TRK | 0 | No watermark field in acquired cards |
| SOS | 140 | Five college marks align with the five college archetypes; Echoverse is an additional mark |
| TLA | 126 | Four nation marks are faction labels, not one-to-one color-pair archetypes |

The set artifacts preserve the observed distribution and sample card names. For TDM and SOS, the relevant clan/college watermark can help prioritize which cards to inspect. TLA's nation marks do not map cleanly to the published color-pair archetypes. Watermarks can guide research; they cannot award or remove synergy points.

## Audit against the acquired catalogs

The initial policy drafts cover 45 archetypes across six acquired sets and include 169 executable signals. Every set mapping references a globally defined detector. The audit stores the source path, catalog size, matched-card count (including zero), and example card names for every signal.

A detector with zero matches in one set is retained and its zero count is recorded. This can indicate an unused leg or a possible false negative; it is informational evidence, not an automatic rejection or action item.

Two important findings from this audit:

- **TRK Dilemma Control** currently has explicit payoff and modal-support matches but no distinct enabler selector matched the acquired card catalog. It is marked `payoff_only`; do not silently promote modal options into enablers.
- An early TDM Mardu rule incorrectly treated a spell whose cost decreased for each attacking creature as an attack payoff. That selector was removed. A cost condition is not a positive payoff.
- Reviewing named guide examples improved coverage: Stalwart Successor is now recognized as an Endure counter payoff; Venerated Stormsinger and Hardened Tactician connect Mobilize tokens to death triggers and card draw; Jeskai Brushmaster's Prowess and Narset's Rebuke's mana production are explicit Two Spells signals.

These are useful findings, not failures. They expose where a published archetype may be an engine/board-development plan without a separate payoff card in the acquired catalog.

## Reference evaluator

Run a complete set evaluation with:

```bash
python3 scripts/archetype_synergy_policy.py \
  --policy website/data/archetype-synergy/TDM.json \
  --cards website/static/data/sets/TDM/scryfall/tdm-cards.json \
  --output /tmp/tdm-archetype-synergy.json
```

The evaluator uses only the local policy JSON and local Scryfall card catalog. It makes no network calls and does not invoke an LLM.

Tests validate every policy selector and execute every acquired card against every archetype:

```bash
python3 -m unittest scripts.test_archetype_synergy_specs scripts.test_archetype_synergy_policy
```

## Integrate gate

Integrate is complete only when:

1. The official archetype taxonomy and source guide are reviewed.
2. Every archetype has a deterministic `scoring_policy`.
3. Every selector uses the supported portable grammar.
4. Every set mapping resolves to a valid global detector, and its audit preserves a non-negative match count (including zero).
5. Watermark evidence is recorded separately and has zero scoring effect.
6. Costs, conditional thresholds, and modal alternatives are handled explicitly.
7. The reference evaluator and policy tests pass.
8. The human reviewer approves the per-archetype interpretations and changes `review_status` to `reviewed`.

Ops validates the executable policy schema and audit. Build Set Page refuses to proceed unless policy IDs and names match the reviewed archetype catalog and the artifact is human-reviewed.

All six current set artifacts remain `needs_review`. The policies are executable drafts, not approved production scoring rules.

## Reusable LLM prompt

Use **Ops → Integrate Archetype Synergy**. The prompt directs the agent to inspect the exact Wizards guide, acquired Scryfall card data, current archetype catalog, the 17Lands retrospective, and the existing policy examples. It requires executable selectors, an audit against every acquired card, watermark exploration, and tests.

The LLM may draft the artifact and audit. It must not mark its own work reviewed, invent card relationships, modify live scoring outputs, or implement Scoring Model 0.2.0 as part of this step.

## Source context

- [What 17Lands Taught Us About Urza's Oculus](../website/content/blog/07-what-17lands-taught-us-about-urzas-oculus.md)
- [Reviewed card guide relationships](reviewed-card-catalog.md)
- [17Lands metric semantics audit](17lands-metric-semantics.md)


## Global detection registry and set-specific mapping (engine 1.2.0)

Reusable card-function detections live in the shared registry at
`website/data/global-synergy-detections.json`. The six acquired set policies
reference these definitions by stable `detection_ref`; they no longer duplicate
the selector body in each archetype signal.

The registry owns the deterministic selector. The set policy owns the context:
archetype, role (enabler/payoff/bridge/support), points, rationale, role caps,
and modal scoring. A detector can therefore be reused by multiple archetypes
and sets without implying that it has the same strategic value everywhere.
The registry records origin examples to make the initial migration traceable;
these are provenance hints, not restrictions on future reuse.

### Coverage and unused legs

Every detector remains valid independently of whether it matches cards in a
particular set. Set audits preserve the observed match count, including zero.
A zero-match leg is an observation and a possible false-negative lead; it is
not automatically deleted, treated as a negative relationship, or made an
action item. Missing evidence remains unknown, never zero-value synergy.
No detector is required to match in every set or archetype.

The current registry was bootstrapped by deduplicating the reviewed selectors
from the six acquired policies. This establishes a shared source of truth
without pretending that every detector is universally relevant. Future
detector additions should be authored as reusable functional detections, then
mapped only where an archetype strategy supports the relationship.

### TRK review interpretation

The TRK observations remain in the set-specific archetype mappings. They are
not all promoted as universal strategy rules: broad charge-counter support,
Officer token production, Planet-token creation, nonbasic-land support, and
other TRK-specific evidence retain their TRK rationale and mapping. The
global registry stores the underlying reusable card-function query; TRK's
archetype mapping explains why that function matters in Star Trek.


## Typed global detection registry (schema version 2)

The canonical registry `website/data/global-synergy-detections.json` declares `schema_version: 2`. Each detector has a stable ID, portable selector, `detection_type`, optional description, and provenance examples. `detection_type` is one of `synergy`, `role.removal`, `role.card_advantage`, `role.ramp`, `role.fixing`, `role.evasion`, `role.finisher`, `role.sweeper`, or `role.recursion`.

The eight `role.*` families are global functional Limited roles. Each family may have multiple detectors; a card can match several detectors in one family and multiple families. Predictive role value counts distinct matched families using the existing `min(5, 2 + distinct role count)` rule. Matched detector IDs, types, descriptions, and roles are retained as score evidence. The Swift `RoleDetectionEngine` is the sole scoring implementation; the Python catalog builder evaluates selectors only to produce inspectable inventory data. The generated detection catalog uses schema version 2 and retains role-only matches even when no archetype policy references them.

Archetype policies continue to reference any global detector through `detection_ref`. Their signal `role` values (`enabler`, `payoff`, `bridge`, `support`) describe the card's relationship to a specific archetype, not its functional Limited role. Reusing a `role.*` detector in an archetype signal is permitted when the archetype strategy warrants it, but a functional-role match alone does not create archetype synergy points. Existing reviewed set policies are intentionally unchanged by the registry migration.
