# Archetype synergy specifications

## Why this is a separate integration artifact

The predictive retrospective shows that generic mechanic detection is not a reliable substitute for understanding a draft archetype. ECL's synergy dimension had the strongest within-set relationship with GIH; TDM's strongest dimension was baseline power; SOS showed a small inverse relationship between synergy potential and GIH. SOS and TLA also lacked reviewed card-archetype relationships in that comparison.

The current generic signals can identify words such as artifact, graveyard, token, sacrifice, and counter. They cannot reliably tell whether a reference is an enabler, payoff, cost, restriction, or incidental text. They also risk counting mutually exclusive modal modes as simultaneous roles.

For that reason, synergy policy is **set-specific and archetype-first**. A card does not receive synergy credit merely because its text contains a familiar mechanic word.

## Artifact contract

Each set has a machine-readable policy at `website/data/archetype-synergy/{SET}.json`. The artifact is loaded by the archetype page and inspected by Ops.

Each archetype entry describes:

- **Strategy basis:** the published archetype plan, grounded in the official Wizards guide.
- **Positive enablers:** what makes the plan possible or more consistent.
- **Positive payoffs:** what explicitly rewards the plan.
- **Interaction:** the causal connection between the enabler and payoff. Shared keywords without that connection earn no synergy.
- **Downside and constraints:** costs, conditions, timing, resource use, color/curve pressure, and fragility.
- **Modal rule:** how to evaluate alternatives without treating mutually exclusive modes as simultaneous capabilities.

The top-level evaluation contract is shared, but the interaction definitions are not. Do not copy a threshold or mechanic rule from one set into another without reviewing that set's archetype guide.

## How a card should be evaluated

1. Identify the archetype's actual plan from the guide.
2. Identify what a card does in that plan: enabler, payoff, bridge, or no demonstrated relationship.
3. Verify the interaction. A keyword or mechanic mention is not enough.
4. Record the costs and restrictions separately from positive synergy.
5. For modal cards, evaluate each mode independently. Credit useful flexibility once; do not add every mode's role as if all modes happen together.
6. Preserve uncertainty. Missing evidence is unknown, not zero and not a negative relationship.
7. Assign a card-archetype relationship only when exact Oracle text and retained source evidence support it. The policy itself does not create card relationships.

A card may be useful in more than one archetype, and an archetype may have several distinct routes. Do not force a card into a single role or a single archetype.

## Review state and Integrate gate

New policy artifacts begin with `review_status: "needs_review"`. Ops reports them as pending. The Integrate gate is complete only when:

- the set's archetype taxonomy is reviewed;
- card identities and source-backed relationships are reviewed;
- the builder taxonomy is explicit and tested;
- the synergy policy covers every published archetype and has been human-reviewed;
- the artifact's `review_status` is changed to `reviewed`.

The Build Set Page workflow independently validates that the artifact exists, has the correct set identity, is marked reviewed, and exactly matches the reviewed archetype names. This prevents a generated page from bypassing the gate.

The first six policy drafts cover HOB, ECL, TDM, TRK, SOS, and TLA. Their initial status is intentionally `needs_review`. The new policy text is not a live scoring change and does not alter existing predictive artifacts.

## Future LLM-assisted review prompt

Use the prompt in **Ops → Integrate Archetype Synergy**. It directs the agent to inspect the acquisition manifest, guide evidence, Scryfall catalog, current reviewed catalogs, and the 17Lands retrospective. The agent may draft a policy and tests, but must leave the review state pending until a human approves it.

An LLM may propose interpretations. It must not invent card relationships, mark its own work reviewed, change published scores, or update the live scoring engine as part of this integration step.

## Source context

- [What 17Lands Taught Us About Urza's Oculus](../website/content/blog/07-what-17lands-taught-us-about-urzas-oculus.md)
- [Reviewed card guide relationships](reviewed-card-catalog.md)
- [17Lands metric semantics audit](17lands-metric-semantics.md)
