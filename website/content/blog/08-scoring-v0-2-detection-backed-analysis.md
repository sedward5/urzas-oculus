---
title: "Scoring v0.2: Let Detections Explain the Card"
description: "How Urza's Oculus expands card analysis with role, synergy, and downside detections—and how we measure agreement with 17Lands."
date: 2026-12-10T23:00:00Z
slug: "scoring-v0-2-detection-backed-analysis"
categories: ["Methodology"]
tags: ["Limited", "Predictive Metrics", "17Lands", "Card Evaluation", "Engineering"]
draft: false
---

A card is more than its body, its keywords, or the number of jobs we can name.

A useful Limited evaluation needs to understand what a card does, what it works with, and what it asks us to give up. It also needs to know when our understanding is incomplete.

That is the focus of scoring v0.2.

We are expanding the analysis without requiring every set's archetype detections to be fully reviewed first. Detection catalogs are living inputs. They should improve the model over time, not hold it hostage.

## Two kinds of progress

Urza's Oculus now treats prediction quality and detection quality as related, but distinct, work.

**The scoring model** turns card facts and matched detections into consistent evaluation dimensions.

**The detection catalog** describes how we recognize mechanics, roles, synergy patterns, and costs in card text.

A detection correction can improve future predictions without changing the scoring algorithm. That is an input improvement, not a new model version. A change to how detections affect a score is an algorithm change and requires a new model version.

This distinction keeps historical predictions meaningful.

## How we evaluate the evidence

Not every set provides equally mature evidence. We prioritize sets with both predictive and 17Lands observations and a completed archetype review.

SOS and TLA currently meet that stronger review standard. Their results receive the most weight when we decide which detection and scoring rules deserve attention.

HOB, ECL, and TDM also have paired observations, but their archetype detection reviews remain preliminary. They are still useful for finding possible problems and testing whether a rule generalizes. They should not outweigh a pattern that appears in a fully reviewed set.

The difference is more than a status flag. In SOS and TLA, human review checked the archetype plans against the actual card interactions: which cards enable a strategy, which cards pay it off, where a mechanic is only a cost or condition, and where modal choices must remain alternatives. That review also helped us avoid treating a shared keyword or a passing rules-text reference as synergy.

For the broader catalog, we moved away from treating every set's detector as an isolated one-off. Common patterns now live in a shared global detection registry, so the same underlying mechanic can be recognized consistently and reused where it applies. We also added regular-expression matching alongside simpler text selectors. Regex lets a detector recognize meaningful wording variations without maintaining a long list of near-identical phrases. The set and archetype origin remains attached as provenance, so a shared definition does not mean every mechanic is indiscriminately applied to every format.

The preliminary sets have not had the same depth of human validation of their archetype strategies and detector relationships. Their detections can still contribute to the model, but we treat their results as weaker evidence when evaluating whether a scoring rule reflects the intended Limited interactions. Human review is important because broader matching only helps when the underlying interaction is correct; regex can recognize more wording, but it cannot decide whether that wording represents useful synergy.

TRK has a completed archetype review, but it is not part of this paired 17Lands comparison. It can inform mechanics and detection design, not observed agreement.

The final scoring engine does not apply a review-status discount to an individual detection. Once a detector is in the published registry, its match is used at face value. Review maturity affects our confidence during model analysis, not runtime arithmetic. Archetype fit is populated from matched detector origins and their enabler, support, and payoff roles; it still cannot know whether a draft actually assembled that archetype. The shared registry provides common detector definitions, while origin metadata preserves the set context that makes those signals relevant.

## What v0.2 changes

### Roles describe capability, not a pile of points

A card may match several detectors for the same role. Those matches now count as one distinct role.

Role value also has diminishing returns. It is capped below the old automatic maximum, and detected downside applies a bounded adjustment. This helps prevent a modal spell from receiving maximum role value simply because its alternative modes match several unrelated selectors.

The registry also recognizes two meaningful omissions:

- Targeted temporary power/toughness reductions and -1/-1 counters can establish conditional removal.
- Basic landcycling can establish fixing because it offers an alternative route to a basic land.

These are targeted additions, not a claim that text matching understands every rules interaction.

### Synergy needs evidence of a mechanic

The previous heuristic rewarded generic words such as artifact, graveyard, token, sacrifice, modified, and counter. That made unrelated references look like positive synergy.

V0.2 uses explicit synergy detections instead. Each detector is applied only to the set or sets named in its `origin_examples`; a detector derived from one set's archetype review cannot leak into another format. The engine groups matched detector roles by archetype, so an enabler and payoff in the same archetype establish a stronger fit than unrelated detections from different archetypes. The synergy dimension reflects the strongest individual archetype fit, not a sum across archetypes.

A mechanic mention is not automatically a benefit. The detector should describe the interaction, not just a word that appears in the text.

### Downside is part of the evaluation

The registry already contains downside detectors for additional costs, restrictions, and ongoing maintenance. V0.2 finally uses those matches.

Downside does not erase a card's role. It moderates role value and contributes to context sensitivity. A sacrifice cost can be a real cost and still be worthwhile when the card provides enough value. The model records that tension rather than treating the cost as either invisible or disqualifying.

### Creature bodies get a wider neutral band

The old creature benchmark treated a small shortfall against twice mana value as a below-baseline body. That was too brittle.

A 4/4 for five mana, for example, should not automatically receive a 2 because its printed stats miss a simple formula. V0.2 reserves the below-baseline label for a more meaningful gap and likewise requires a clearer surplus before awarding above-baseline credit.

This is still a universal heuristic. It does not claim that every set has the same creature curve.

## What the 17Lands comparison tells us

Our frozen v0.1.0 retrospective includes 1,218 cards with both predictive and observed metrics across five sets.

| Set | Paired cards | Oculus vs. GIH rank correlation |
|---|---:|---:|
| SOS — reviewed | 235 | 0.092 |
| TLA — reviewed | 278 | 0.070 |
| HOB — preliminary | 176 | 0.081 |
| ECL — preliminary | 266 | 0.051 |
| TDM — preliminary | 263 | 0.206 |

Across all five sets:

- 154 cards landed within five percentile points of their 17Lands rank.
- 270 landed within ten percentile points.
- Mean absolute rank difference was 30.88 percentile points.
- The card-count-weighted mean set Spearman correlation was 0.1012.

The best overall correlation came from TDM, but its detection review is preliminary. It is a useful signal, not the strongest evidence for deciding what a fully reviewed model should do.

The reviewed SOS and TLA results are modest. They show that we have not yet demonstrated reliable prediction of observed card performance.

That is the honest baseline.

The same two reviewed sets show both isolated successes and substantial misses:

| Set | Closest agreement | Rank gap | Largest overrating | Rank gap | Largest underrating | Rank gap |
|---|---|---:|---|---:|---|---:|
| SOS | Fractal Mascot | 0.0 pp | Glorious Decay | +91.5 pp | Together as One | −94.4 pp |
| TLA | Avatar's Wrath | −0.4 pp | Waterbender Ascension | +97.3 pp | The Earth King | −93.1 pp |

The examples have meaningful sample sizes: Fractal Mascot had 27,332 GIH copies, Avatar's Wrath 6,831, Glorious Decay 3,082, Together as One 19,184, Waterbender Ascension 4,021, and The Earth King 13,518.

The disagreement pattern is especially useful. We still underrate creatures that have useful text beyond their printed body, while some multi-role or modal cards receive too much credit for capability without enough attention to restrictions and costs. The new conditional-removal detector and wider creature-body neutral band address part of the first problem. Detection-backed synergy and downside adjustments address part of the second.

These are targeted hypotheses, not proof that the revised rules will fix each card. The same-input v0.2 rerun below tests whether the changes help the same paired population.

**We ran v0.2 before merging, against the same pinned Scryfall inputs and the same 17Lands observation snapshots.** The comparison paired 1,218 cards across ECL, HOB, SOS, TDM, and TLA. Both model versions were ranked within each set before comparing them with raw Game-in-Hand win rate.

The fully reviewed SOS and TLA population contains 513 paired cards. On that higher-confidence subset, v0.2 improved every aggregate measure reported by the evaluator: within-five-percentile agreement rose by 0.78 percentage points, within-ten agreement rose by 1.75 points, mean absolute rank gap fell by 1.87 points, and the card-count-weighted mean set Spearman correlation increased by 0.0976.

Across all five paired sets, the result is more mixed. Within-five agreement slipped from 12.64% to 12.56% (a 0.08-point regression). Within-ten agreement rose from 22.17% to 23.56% (+1.39 points), mean absolute rank gap fell from 30.88 to 29.77 points, and weighted mean set Spearman correlation increased from 0.1012 to 0.1648.

The contrast between review groups is encouraging, though it is not proof of causation. The reviewed SOS/TLA group gained 0.0976 in weighted mean set Spearman correlation. The preliminary ECL/HOB/TDM group gained 0.0389—about 40% as much. The reviewed group also improved across all four aggregate measures, while the preliminary group improved in within-ten agreement and correlation but regressed in within-five agreement. Its mean rank gap improved only slightly.

There are important exceptions. ECL, despite being preliminary, had the largest per-set correlation gain. TDM regressed on correlation and mean rank gap. We have only two reviewed sets and three preliminary sets, so this is a useful association to investigate, not evidence that review depth alone caused the difference. The stronger reviewed-set result supports giving human-validated archetype work more weight when we analyze the model, while continuing to use preliminary sets to find regressions and test generalization.

These are retrospective comparisons, not proof that every card got better. The full report preserves per-set results and the largest individual disagreements so we can inspect regressions rather than hide them.

{{< evaluation-charts >}}


## Detection coverage and scope

The registry now contains 157 set-scoped synergy detectors, 25 functional-role detectors, and four downside detectors. All synergy detectors are referenced by set policies, and an exact-selector audit found no duplicates.

Role coverage now includes token generation, tap-down interaction, variable card draw, cast-from-exile value, and multi-land ramp. We also corrected targeted-removal detection so blinking your own creature is not mistaken for removal, and graveyard recursion is not mistaken for bounce.

Archetype fits are derived from the matched detector origins. Enabler, support, and payoff signals are grouped within the same archetype. Unrelated detections from different archetypes do not accumulate into an artificially high synergy score. This uses the archetype work already present in the registry without introducing per-set scoring coefficients.

## Why we are not adding set coefficients yet

Sets differ. Some reward synergy heavily. Others reward efficient standalone cards, fast curves, or reliable interaction.

A future model may need coefficients for format speed, synergy density, or the value of particular roles. But those coefficients need evidence that can be reasoned about before release.

Retrospective win rates can help us understand a completed format. They cannot be a prerelease input. We should first see how far a consistent, one-size-fits-all rules model can go with better mechanic recognition and more honest treatment of downside.

If a universal model reaches a clear ceiling, we can revisit set-specific reasoning with a stronger mechanical basis. We should not add coefficients simply because one set's results look different.

## How we measure progress

We keep the prediction and observation streams separate.

For each model version, we compare the same cards and the same pinned 17Lands snapshot. The primary outcome is raw Game-in-Hand win rate. We also report rank correlation, within-five and within-ten percentile agreement, and mean absolute rank gap.

We inspect Average Taken At separately because draft preference and in-game performance answer different questions. We also review play rate and sample counts to understand whether a surprising GIH result has enough support.

The GIH count is copy-weighted. It is not a count of independent games, and a card's result is influenced by the decks and players that use it. These metrics are useful observations, not a perfect ground truth for every individual card.

The goal is not to reproduce 17Lands. It is to make Oculus predictions more useful while preserving the reasons behind them.

## A model that can keep learning

Detection review will continue after v0.2. We can correct a selector, consolidate redundant logic, or add a missing mechanic as the catalog evolves. Those changes affect future predictions when the inputs are regenerated, but they do not create a new scoring version by themselves.

When the scoring rules change, we publish a new model version and compare it with the previous one.

That gives us a cleaner development loop: understand the card, detect the relevant mechanics, score them consistently, compare the result with observations, and keep the misses visible.

The point is not to make every card look good on paper. It is to get better at knowing why a card is good, when it is not, and what we still do not understand.

---

*Scoring model: predictive-rules-0.2.0. Frozen comparison baseline: predictive-rules-0.1.0; 17Lands public PremierDraft, user group all; raw GIH is the primary outcome. Review status reflects the analysis inputs, not runtime score discounts. V0.2 was evaluated against the same Scryfall source hashes and 17Lands observation snapshots as the frozen v0.1.0 baseline. Weighted correlation and rank-gap figures use the evaluator's full-precision comparison output.*
