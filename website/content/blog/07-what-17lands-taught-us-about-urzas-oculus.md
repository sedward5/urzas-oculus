---
title: "What 17Lands Taught Us About Urza’s Oculus"
description: "A five-set retrospective compares Oculus predictions with 17Lands and identifies ranking errors, data gaps, and opportunities to improve Limited card evaluation."
date: 2026-12-06T10:00:00Z
slug: "what-17lands-taught-us-about-urzas-oculus"
categories: ["Methodology"]
tags: ["Limited", "Predictive Metrics", "17Lands", "Card Evaluation", "Engineering"]
draft: false
---

A predictive model should be willing to be wrong.

That sounds obvious, but it is easy to forget when a scoring system produces plausible explanations. A card has a strong body. It fills several roles. Its text contains familiar synergy signals. The resulting score looks reasonable.

Then the format happens.

Players draft the cards, build decks, and play games. Some predictions hold up. Others do not. A few fail in ways that reveal something important about the model itself.

This is our first broad retrospective comparing Urza’s Oculus predictive metrics with observed 17Lands performance. It covers five Limited environments and 1,218 cards with both kinds of data.

The goal is not to make Oculus imitate 17Lands. The goal is to understand where our reasoning works, where it breaks, and what the next version should learn.

## The comparison population

We now have five sets with both predictive and observed metrics:

| Set | Draft environment | Paired cards | Source game rows | Cards with reviewed archetype relationships | Unlinked 17Lands records |
|---|---|---:|---:|---:|---:|
| HOB | The Hobbit | 176 | 323,114 | 26 | 17 |
| ECL | Lorwyn Eclipsed | 266 | 536,566 | 19 | 27 |
| TDM | Tarkir: Dragonstorm | 263 | 552,428 | 17 | 23 |
| SOS | Secrets of Strixhaven | 235 | 582,914 | 0 | 111 |
| TLA | Avatar: The Last Airbender | 278 | 562,924 | 0 | 69 |
| **Total** | | **1,218** | **2,557,946** | **62** | **247** |

Every observed dataset uses Limited PremierDraft and the all user group. The snapshots were generated between December 2 and December 5, 2026.

The paired-card count is the number of cards with a predictive record and a linked observed GIH value. It is not the total number of cards in each set.

TRK, SOA, and SPG currently have predictive artifacts but no corresponding paired 17Lands dataset in this comparison. They are not failures or zeroes. They are outside this retrospective.

## What exactly are we comparing?

The predictive engine emits independent ordinal dimensions. It does not produce an aggregate pick grade.

The website's Card Explorer adds a presentation-layer index:

**Oculus Index = 50% baseline power + 30% role value + 20% synergy potential**

Context sensitivity and archetype fit remain separate. They do not contribute to this index.

For the retrospective, we calculate that same index for every paired card. We then rank the cards within each set by Oculus Index and by raw 17Lands Game-in-Hand win rate.

We use midranks for tied values. Both rankings use the same paired-card population. This avoids comparing an Oculus ranking over one pool with a 17Lands ranking over another. The per-card GIH count is a copy-weighted observation count, not a count of independent games. Low-count cards therefore deserve extra caution. The combined artifact also includes an Oculus-smoothed GIH estimate using a prior weight of 40 toward the set baseline. That is our own diagnostic, not a 17Lands-published metric. For example, Gleaming Splendor's raw GIH is 39.05%, while the smoothed estimate is 40.54%. Raw GIH is the primary comparison here.

The primary statistic is Spearman rank correlation. It measures whether cards ranked higher by Oculus also tend to rank higher by 17Lands.

A value near 1 indicates strong agreement. A value near 0 indicates little monotonic relationship. A value below 0 indicates an inverse relationship.

We also compare Oculus Index with 17Lands Average Taken At (ATA). Lower ATA means a card was selected earlier. This is a separate signal from game performance.

The full flattened comparison is available in the [retrospective CSV](/data/analysis/predictive-retrospective-2026-12.csv). It contains 1,546 rows: 1,218 paired cards, 81 predictive-only cards, and 247 observed records without a linked printing ID. It includes card-level dimensions, feature IDs, raw 17Lands GIH, the separate Oculus-smoothed estimate, sample counts, provenance, and within-set percentile differences.

## The headline: agreement is modest

| Set | Oculus vs. GIH rank correlation | Oculus vs. ATA rank correlation |
|---|---:|---:|
| HOB | 0.081 | 0.042 |
| ECL | 0.051 | 0.001 |
| TDM | **0.206** | **−0.229** |
| SOS | 0.092 | −0.063 |
| TLA | 0.070 | 0.051 |

TDM is our strongest result. It is still a modest correlation, not a validation of the model.

The other four sets show very little overall ranking agreement. None demonstrates a strong relationship between the current index and GIH performance.

Across all 1,218 paired cards:

- 154 cards are within five percentile points of their 17Lands rank.
- 270 cards are within ten percentile points.
- The mean absolute rank difference is 30.9 percentile points.

That means only about one card in eight lands within five percentile points. Fewer than one in four lands within ten.

This is not the result we would want from a mature pick-order model. It is a useful result for an experimental one. It tells us that plausible explanations and recognizable features are not enough.

The index is not yet a validated pick-order predictor.

## Where the model gets close

There are individual cards where the two rankings nearly line up.

| Set | Card | Oculus Index | 17Lands GIH | Rank difference |
|---|---|---:|---:|---:|
| HOB | Plunder the Trollshaws | 3.3 | 59.49% | +0.3 pp |
| ECL | Surly Farrier | 2.5 | 54.16% | +0.2 pp |
| TDM | Dismal Backwater | 2.8 | 55.96% | +0.4 pp |
| SOS | Fractal Mascot | 2.5 | 54.66% | 0.0 pp |
| TLA | Avatar's Wrath | 2.5 | 54.49% | −0.4 pp |

These are close relative rankings, not equal measurements. The index is not a percentage and should never be read as one.

The broader pattern is more interesting than any single match. TDM has the strongest relationship between the composite index and GIH. Its baseline-power dimension also has the strongest individual relationship with GIH.

That suggests the model's standalone-power heuristics sometimes capture useful information. It does not establish that the same heuristics generalize to every format.

## Where the model misses

The largest disagreements are not random-looking. They point toward specific weaknesses.

A positive rank difference means Oculus ranks a card higher than 17Lands. A negative difference means Oculus ranks it lower.

| Set | Card | Oculus Index | 17Lands GIH | GIH copies | Maindeck play rate | Direction |
|---|---|---:|---:|---:|---:|---|
| HOB | Gleaming Splendor | 3.5 | 39.05% | 420 | 19.8% | Too high |
| HOB | Thorin, Mountain-king | 2.0 | 63.34% | 4,152 | 87.1% | Too low |
| ECL | Impolite Entrance | 3.3 | 44.29% | 1,935 | 9.5% | Too high |
| ECL | Gloom Ripper | 2.0 | 66.60% | 11,425 | 83.3% | Too low |
| TDM | Heritage Reclamation | 3.8 | 50.10% | 7,626 | 13.3% | Too high |
| TDM | Sibsig Appraiser | 2.0 | 59.46% | 116,821 | 92.8% | Too low |
| SOS | Glorious Decay | 4.1 | 51.01% | 3,082 | 6.3% | Too high |
| SOS | Together as One | 2.0 | 65.95% | 19,184 | 87.0% | Too low |
| TLA | Waterbender Ascension | 3.8 | 45.36% | 4,021 | 51.1% | Too high |
| TLA | The Earth King | 2.0 | 65.47% | 13,518 | 91.1% | Too low |

These are candidates for investigation, not declarations that 17Lands is always right. GIH is affected by deck construction, player selection, archetype, and the games in which a card is drawn. The sample count matters too.

Gleaming Splendor has only 420 GIH observations. Sibsig Appraiser has more than 116,000. Those are not equally strong pieces of evidence.

Still, the recurring pattern deserves attention.

### We underrate creatures that do useful work

Several of our largest misses are creatures that receive the same default treatment:

- Baseline power falls to 2 because the printed body misses a simple mana-value benchmark.
- Role value remains 2 because no high-value role is detected.
- Synergy potential remains 2 because the text does not contain enough tracked signals.

The resulting index is 2.0.

Gloom Ripper is a good example. Its printed body is a 4/4 for five mana, which falls below the current body benchmark. Its enters-the-battlefield ability can pump one of your creatures and shrink an opposing creature, with the effect scaling from your Elf count and graveyard.

The current text rules do not recognize that conditional shrink effect as removal. They also do not recognize the complete power/toughness interaction as a meaningful combat role. The creature is left with a curve-filler label.

The observed raw GIH result is 66.60%, across 11,425 copies. Wizards' [Lorwyn Eclipsed release notes](https://magic.wizards.com/en/news/feature/lorwyn-eclipsed-release-notes) document the card's Elf-scaled effect.

This is not a reason to simply increase every creature's baseline. It is evidence that our creature model needs to understand more than printed power and toughness.

It should recognize temporary power and toughness changes, conditional removal, combat impact, and tribal scaling. It should also understand the format's creature benchmarks rather than applying one simple body formula everywhere.

### We overrate effects without evaluating their restrictions

The opposite pattern appears in several spells.

A card can receive a baseline boost for detected removal or card advantage. It can then receive additional role value for those labels. Mechanical text can add synergy potential too.

But the current engine does not reliably ask:

- How narrow is the effect?
- How often is the relevant target available?
- Does the card replace itself or create card disadvantage?
- Are its modes mutually exclusive?
- How much mana does the effect require?
- Does the opponent receive a meaningful benefit?
- Is the condition realistic in this format?

Heritage Reclamation illustrates the problem. Its detected roles include artifact hate, card advantage, interaction, modal, and removal. The role-value dimension is 4. Its raw GIH is 50.10%, and its maindeck play rate is 13.3%.

Glorious Decay makes the problem even clearer. It receives an Oculus Index of 4.1 and a role-value score of 5. The detected roles include card advantage, evasion, removal, and modal. Its raw GIH is 51.01%, with a 6.3% maindeck play rate.

These cards show why role labels cannot simply be counted as independent capabilities. A modal card may offer alternatives, not all of those effects at once. That does not prove either card is bad. It shows that recognizing several jobs is not the same as evaluating how well the card performs them.

## What the individual dimensions tell us

The composite index can hide the source of a mistake. Looking at the dimensions separately gives us a more useful diagnostic.

| Set | Baseline power | Role value | Synergy potential | Context sensitivity |
|---|---:|---:|---:|---:|
| HOB | 0.038 | 0.072 | 0.134 | 0.066 |
| ECL | 0.004 | 0.043 | **0.205** | 0.014 |
| TDM | **0.187** | **0.152** | 0.015 | 0.093 |
| SOS | 0.078 | 0.083 | −0.051 | 0.047 |
| TLA | 0.065 | 0.030 | 0.057 | 0.016 |

These are Spearman correlations between each ordinal dimension and raw 17Lands GIH, calculated within each set.

There is no universally strongest dimension.

ECL's strongest relationship is synergy potential. TDM's is baseline power. SOS actually shows a small inverse relationship between synergy potential and GIH.

That is a warning against assuming that a feature's intuitive meaning guarantees its predictive value. SOS and TLA currently have no reviewed archetype relationships at all, so their synergy assessments rely entirely on the coarse mechanic-text signals.

Context sensitivity is especially important to interpret correctly. A high context score means the card contains more recognized conditional or choice language. It does not mean the card is strong, weak, or appropriately penalized.

The current index excludes context sensitivity entirely. That is deliberate, but it means the index cannot account for a condition that makes an otherwise impressive card unreliable.

## A code review reveals three concrete scoring gaps

The data tells us where to look. The implementation explains why some of those errors happen.

The current rules live in [PredictiveScoringEngine.swift](https://github.com/sedward5/urzas-oculus/blob/main/Sources/UrzasOculusCore/ScoringEngine/PredictiveScoringEngine.swift) and [CardEvaluationEngine.swift](https://github.com/sedward5/urzas-oculus/blob/main/Sources/UrzasOculusCore/ScoringEngine/CardEvaluationEngine.swift).

### 1. Synergy counts signals, not interactions

The synergy engine recognizes seven generic text signals:

- Artifact
- Graveyard
- Token
- Second card
- Sacrifice
- Modified
- Counter

It adds a point when at least two distinct signals appear. Reviewed archetype relationships can add more.

The engine does not determine whether a signal is beneficial, harmful, or merely descriptive.

A sacrifice reference might be an enabler. It might also be a costly condition. A counter reference might describe a payoff, a restriction, or a burden.

The model does not distinguish those cases.

It also does not verify that two signals interact. A card mentioning artifacts and counters receives the same mechanical bonus whether those mechanics work together or not.

This can misrepresent downside as positive synergy.

**Next step:** represent mechanics as structured evidence. Record whether each mechanic is a benefit, cost, condition, restriction, or payoff. Require an actual relationship before awarding synergy value.

### 2. Modal flexibility is recognized but not valued

The role classifier recognizes explicit choices and assigns the modal role.

But modal is absent from the high-value role set used by the role-value formula.

That means a card with two useful alternative modes may receive no credit for its flexibility.

There is another subtle problem. If the modes trigger different role suggestions, the engine can count both roles as though the card performs both simultaneously.

It does not understand that choosing one mode excludes the other.

**Next step:** evaluate mode quality, coverage, timing, and restrictions. A modal card should receive credit for useful alternatives, not simply for having more text or more labels.

### 3. Basic landcycling is invisible to the fixing detector

The current fixing rule looks for library searches for basic lands or land cards.

It does not recognize basic landcycling. It does not model cycling as an alternative use of a spell.

This is a meaningful omission in Limited.

Basic landcycling can turn a narrow or expensive spell into a source of fixing. It can also reduce color screw and make a card easier to include in a deck that might otherwise leave it in the sideboard.

The engine currently misses that value entirely.

Fixing more broadly is underdeveloped. The predictor does not evaluate colored-pip difficulty, dual lands, or how a land's available colors improve deck consistency. Scryfall color and color identity are available, but the scoring engine does not use them to assess mana accessibility.

**Next step:** add explicit fixing and cycling recognition. Treat landcycling as both an alternative mode and a potential mana-consistency contribution.

## The data pipeline has its own gaps

Not every missing comparison is a scoring problem.

The current combined artifacts join observed metrics to predictive records by Scryfall printing ID. That is the right default identity boundary. An Oracle ID alone does not identify a unique printing or draft-environment role.

But the reconciliation work is not yet fully reflected in the combined metrics.

| Set | 17Lands records without a linked printing ID | Additional same-set front-face matches in reconciliation | Cross-set candidates |
|---|---:|---:|---:|
| HOB | 17 | Not yet audited | Not yet audited |
| ECL | 27 | Not yet audited | Not yet audited |
| TDM | 23 | 13 | 10 |
| SOS | 111 | 36 | 3 |
| TLA | 69 | Not yet audited | Not yet audited |

The SOS reconciliation report resolves 274 of 346 observed metric names. That includes 235 exact same-set matches, 36 front-face matches, and three cross-set matches. Seventy-two remain unmatched.

The TDM report resolves all 286 observed metric names. That includes 263 exact same-set matches, 13 front-face matches, and ten cross-set matches.

Yet the current combined artifacts report only 235 linked SOS records and 263 linked TDM records.

The reconciliation artifacts are separate from the combined-metrics builder. The builder currently consumes printing IDs supplied by the observed artifact. It does not consume the additional reconciliation results.

The front-face matches deserve review and a safe identity-preserving join. Cross-set candidates need a separate policy. We should not blindly merge a Special Guest printing into a main-set card record.

This matters because a missing observed value must never be interpreted as zero or as a bad prediction.

There is also an unresolved 17Lands eligibility caveat. Oculus does not yet reproduce the upstream whole-game consistency exclusion exactly. GIH observations are copy-weighted, not independent game samples. The current metrics are useful evidence, but they are not exact 17Lands parity.

See the [17Lands metric semantics audit](https://github.com/sedward5/urzas-oculus/blob/main/docs/17lands-metric-semantics.md) for the full contract.

## What we should change next

The retrospective suggests a sequence of bounded improvements. It does not justify changing weights until the underlying features are more accurate.

### Priority 1: improve role and effect recognition

- Detect temporary power/toughness changes, including negative modifiers.
- Recognize conditional creature interaction and combat effects.
- Distinguish removal from narrow artifact or enchantment hate.
- Evaluate card advantage with its costs and restrictions.
- Avoid counting mutually exclusive modes as simultaneous roles.

### Priority 2: model downside and alternative value

- Add explicit conditions, costs, and restrictions.
- Recognize modal flexibility and evaluate the quality of alternatives.
- Recognize cycling and basic landcycling.
- Improve fixing detection, including color access and pip requirements.
- Separate a mechanic's presence from whether it helps the player.

### Priority 3: improve set and deck context

- Use reviewed archetype relationships where they exist.
- Build the missing SOS and TLA relationship catalogs.
- Add format-specific creature and removal benchmarks.
- Eventually account for curve pressure, set speed, and deck needs.

### Priority 4: build a real calibration loop

Keep the predictive and observed data separate.

For every model version, preserve its original prediction and declared cutoff. Compare it with later observations without rewriting history.

Evaluate GIH, play rate, and ATA separately. They answer different questions.

Use held-out sets to test changes. Do not tune a rule against the same outliers used to invent it and then call the result validation.

The goal is not to maximize correlation with one metric. It is to improve Limited evaluation while retaining explainable reasons and honest uncertainty.

## Guidance for future model reviews

This retrospective should also be useful as context for future LLM-assisted engineering work.

A future reviewer should use the CSV and source artifacts to identify hypotheses, not to invent card scores.

A good proposed rule change should include:

1. The observed failure pattern.
2. The relevant card-text or Scryfall feature.
3. The expected positive and negative cases.
4. At least one card that should improve.
5. At least one card that must not be incorrectly promoted.
6. A deterministic test with an explicit expected result.
7. A model-version change if scoring semantics change.

Do not turn a correlation into a keyword rule. Do not assume every low-GIH card is bad. Do not treat every high-GIH card as universally strong.

Most importantly, never let an LLM write directly into published predictions. It can help review evidence and propose tests. The deterministic engine remains the source of truth.

## Reproduce the comparison

The [retrospective CSV](/data/analysis/predictive-retrospective-2026-12.csv) is generated from the canonical combined metrics artifacts.

Run the exporter from the repository root:

~~~bash
python3 scripts/analyze_predictive_retrospective.py
~~~

The CSV preserves three distinct populations:

- Cards with both predictive and observed metrics.
- Predictive cards without a linked GIH observation.
- Observed 17Lands records without a linked Scryfall printing ID.

Rank percentiles and rank differences are populated only for the first group. Missing values remain empty.

The source artifacts remain authoritative. The CSV is a convenient analytical view, not a replacement for their provenance or schema.

## The point of the exercise

The most encouraging result is not that TDM reached a correlation of 0.205.

It is that we can now identify recurring mistakes, trace them to specific rules, and propose testable improvements.

We have evidence that some standalone evaluations work. We also have evidence that our role and synergy systems can confuse possibility with value.

The next version should understand more of what a card actually does, including what it gives up and what other options it provides.

That is how Urza's Oculus should improve: not by becoming better at explaining its existing scores, but by becoming better at recognizing when those scores are wrong.

---

*Model under review: predictive-rules-0.1.0. Observed source: 17Lands public PremierDraft datasets, user group all. Primary comparison uses raw GIH; the separately reported Oculus-smoothed estimate uses a prior weight of 40. Comparison snapshot: December 2–5, 2026. All findings are retrospective and provisional.*
