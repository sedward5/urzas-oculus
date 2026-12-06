---
title: "How Urza’s Oculus Predictive Card Scores Work"
description: "A practical look at how Oculus evaluates Limited cards, weights its predictive dimensions, and turns scores into relative letter grades."
date: 2026-12-06T10:00:00Z
slug: "how-urzas-oculus-predictive-card-scores-work"
categories: ["Methodology"]
tags: ["Limited", "Predictive Metrics", "Card Evaluation", "Scryfall"]
draft: false
---

A useful Limited evaluation should do more than label a card good or bad. It should explain *why* a card looks promising, what jobs it can perform, and where its value depends on the rest of the deck.

That is the idea behind the predictive metrics in Urza’s Oculus.

One important piece of context: **the Oculus predictive model was designed independently of 17Lands scoring data.** It does not learn from draft picks, game outcomes, or another service’s card grades. Its inputs are card characteristics from Scryfall, deterministic rules, and explicitly reviewed archetype relationships when available.

This is an explainable, experimental rules model. It is not a trained machine-learning model. Its grades are a structured starting point for evaluating a card, not a promise about how a draft or game will go.

## The short version: four dimensions, one index, one relative grade

The predictive engine produces four dimension scores:

1. **Baseline power** — how much the card appears to contribute on its own.
2. **Role value** — how many important Limited jobs the card appears able to perform.
3. **Synergy potential** — how many explicit connections the card has to mechanics or reviewed archetype relationships.
4. **Context sensitivity** — how much the card's value appears to depend on a condition, choice, or board state.

It can also record **archetype fit** when a card has an explicitly reviewed relationship to a named archetype. That fit is reported separately.

Each dimension uses a 1–5 ordinal scale. These are ordered assessments, not percentages:

| Score | Meaning |
|---:|---|
| 1 | Weak |
| 2 | Limited |
| 3 | Functional |
| 4 | Strong |
| 5 | Exceptional |

The current Card Explorer calculates the **Oculus Pick Index** from three dimensions:

`Oculus Index = (Baseline × 0.50) + (Role × 0.30) + (Synergy × 0.20)`

Context sensitivity and archetype fit are deliberately excluded. Context sensitivity describes *variability*, not strength. Archetype fit is a separate, lane-specific assessment.

Card Explorer then ranks index values against the other cards in the displayed draft environment and assigns a letter grade. **The letter is relative to the card pool, not an absolute rating.**

## 1. Baseline power: what does the card do without help?

Baseline power starts at 3, the model's functional Limited baseline. Structural rules can move it up or down.

### Creatures: compare the body with mana value

For a creature with usable power and toughness, the model adds the stats and compares the total with mana value:

| Body compared with mana value | Baseline result |
|---|---:|
| Power + toughness is at least `(2 × mana value) + 1` | 4 |
| Power + toughness is below `2 × mana value` | 2 |
| Between those thresholds | 3 |

This is intentionally simple. A 2-mana 4/3 has a total body of 7. The model's upper threshold is 5, so it receives a 4. A 3-mana 2/3 has a total body of 5. The lower threshold is 6, so it starts at 2.

The model then checks a short list of Scryfall keywords: flying, menace, deathtouch, ward, and hexproof. A matching keyword adds one point, up to a maximum of 5.

A below-benchmark creature with flying can therefore move from 2 to 3. The model recognizes evasion, but it does not calculate how many flyers a format can block or how valuable flying is in a particular matchup.

### Noncreatures: look for a few high-impact effects

When the creature-body rule does not apply, the engine uses these structural checks:

- Detected removal at mana value 3 or less raises baseline power to 4.
- Detected card advantage, a sweeper, or a finisher raises it to 4.
- Mana value 6 or greater without a detected finisher lowers it to 2.
- Otherwise, the baseline remains 3.

These are broad signals, not a complete efficiency analysis. A conditional removal spell and an unconditional answer can trigger the same rule. The current model does not evaluate the full exchange rate between mana, timing, restrictions, and the threat being answered.

## 2. Role value: how many important jobs can it do?

A Limited deck needs cards that fill jobs: removal, card advantage, ramp, fixing, evasion, finishers, sweepers, and recursion.

The role classifier scans Oracle text and type lines for recognizable structures. Examples include:

- “Destroy target” or “exile target” for removal.
- “Counter target spell” for interaction.
- “Add {” for possible mana production.
- “Search your library for a basic land” for fixing.
- “Draw a card” for card advantage.
- “Create a … token” for token production.
- “Choose one” or “choose two” for modal effects.
- “Return target card from your graveyard” for recursion.
- “Flying” or “can't be blocked” for evasion.
- Creature type lines for a possible curve-filler role.

Those matches create role suggestions. They do not prove that a card is good at the job. A spell can be removal and still be too expensive, too narrow, or too conditional to be an attractive pick.

The role-value calculation counts distinct detected roles from this high-value group: **removal, card advantage, ramp, fixing, evasion, finisher, sweeper, and recursion.**

`Role Value = min(5, 2 + number of distinct high-value roles)`

A card with no detected high-value role starts at 2. One detected role produces 3. Two produce 4. Three or more reach 5.

Other labels—interaction, token maker, modal, and curve filler—remain useful descriptions, but do not independently increase this calculation. The engine does not treat every possible label as an equally valuable contribution.

## 3. Synergy potential: what does the card connect to?

A build-around can be excellent with enough support and mediocre without it. A payoff matters when the deck can produce the thing it rewards.

The current engine uses two kinds of signals.

**Reviewed archetype relationships.** A relationship can identify a card as an enabler, payoff, supporting card, or signpost for a named archetype. Only relationships marked as reviewed are accepted. A suggestion or unreviewed guess does not count.

**Mechanic signals.** The engine checks Oracle text for these terms:

- artifact
- graveyard
- token
- second card
- sacrifice
- modified
- counter

The calculation starts at 2. It adds up to two points for reviewed synergy relationships, then adds one point if at least two distinct mechanic signals are present. The result is capped at 5.

This measures *potential connections*, not proof that a draft deck contains enough support. The engine does not know what you drafted, how many enablers you opened, or whether an archetype is available at the table.

## 4. Context sensitivity: when does the card need the right situation?

Some cards work in almost any board state. Others need a condition, a choice, a particular number of permanents, or another card.

The engine looks for these phrases in Oracle text:

- “if you”
- “whenever”
- “when you”
- “for each”
- “as long as”
- “unless”
- “choose one”
- “you may”
- “among”

The score starts at 2 and increases by one for each distinct phrase detected, up to 5.

This is not a bonus. A context score of 5 does **not** mean a card is stronger than one with a 2. It means the rules text contains more explicit conditional or choice signals. A conditional card may be powerful when its condition is easy to meet; a card with few such signals can still depend on matchup and board state.

Context sensitivity is displayed as its own dimension, but it does not feed the Oculus Pick Index.

## 5. Archetype fit: a separate answer for each lane

A card can be excellent in one archetype and ordinary in another. Color identity alone is not enough to establish that relationship.

Oculus accepts explicit, reviewed card-to-archetype relationships. When a relationship is present, the current implementation assigns a fit of 4 when the reviewed role is a payoff or signpost, and 3 for other reviewed relationship roles.

That is deliberately modest. It records that a relationship has been reviewed; it does not estimate the density of support in a particular draft environment. Cards without reviewed relationships have no archetype-fit score. Missing is not zero.

Archetype fit is not included in the general Pick Index today. It remains a separate piece of context until the relationship catalog and scoring approach mature.

## What Scryfall information actually changes the score?

Scryfall provides much more information than the model currently uses.

| Scryfall field | Used? | How it matters |
|---|---|---|
| Mana value (`cmc`) | Yes | Creature-body benchmark, cheap-removal check, and high-cost penalty |
| Power and toughness | Yes | Added together for the simple creature-body benchmark |
| Type line | Yes | Identifies creatures and helps suggest the curve-filler role |
| Oracle text | Yes | Supplies role, synergy, and context text patterns |
| Keywords | Yes | A short list of combat/resilience keywords can raise baseline power |
| Reviewed archetype relationship | Yes, when supplied | Can add synergy signals and a separate archetype-fit record |
| Rarity | **No** | Never read by the predictive scoring engine |
| Color and color identity | No | Not currently used to adjust the score |
| Exact mana symbols or colored-pip requirements | No | The model uses mana value, not a full color-commitment calculation |
| Set code and Oracle ID | Identity/provenance | Identify and trace a card; they do not add strength points |
| Prices, EDHREC rank, legality, collector number, artwork | No | Not scoring inputs |

### Why rarity does not count

Rarity is a product and set-design label, not a reliable measurement of Limited strength. A common can be a format-defining card. A rare can be narrow, situational, or difficult to cast.

The engine deliberately does not use rarity as a shortcut or proxy for power.

### Why exact mana cost is not enough yet

Mana value is useful, but it is not the whole cost. A card that costs `{1}{W}{W}` can be harder to cast on curve than one that costs `{2}{W}`, even though both have mana value 3. The current predictor does not model that distinction. It also does not model color requirements, format speed, curve pressure, or whether a deck can reliably enable an effect.

### Why printed power and toughness can be misleading

The body benchmark is a starting point, not combat simulation. It does not understand blocking patterns, trades, creature sizing in the format, or how a creature's ability changes combat.

It also has an important structural boundary: the model checks whether the card's type line identifies it as a creature before applying the body benchmark. A Vehicle or Spacecraft that becomes a creature only after meeting a condition is not treated as an ordinary creature body by this rule.

## Five cards, five different scoring stories

These examples use the current published card data for TRK, TLA, and TDM. The index and percentile are calculated from each card's current set pool. They are illustrations, not permanent grades: a model update or changed draft-environment card pool can change the result.

### 1. 70,000 Light-Years from Home — cheap removal

![70,000 Light-Years from Home](https://cards.scryfall.io/normal/front/0/2/02080f42-863a-471b-992b-67e35ef1b7b7.jpg?1786005780)

*TRK · Sorcery · Mana value 2 · Uncommon*

| Dimension | Score | Why |
|---|---:|---|
| Baseline power | 4 | Detected removal at mana value 3 or less |
| Role value | 3 | One high-value role: removal |
| Synergy potential | 2 | No current mechanic or reviewed-relationship bonus |
| Context sensitivity | 2 | No tracked conditional phrase |
| **Oculus Index** | **3.3** | 4 × 0.50 + 3 × 0.30 + 2 × 0.20 |
| **Current grade** | **A−** | 87.7th percentile in TRK |

This is the noncreature path. The model recognizes a meaningful standalone effect without needing a creature body. The targeted exile text creates removal and interaction role suggestions; the removal role plus low mana value raises baseline power.

The opponent's basic-land search is a real drawback, but the current rules do not quantify that compensation. A future rate assessment should capture it.

### 2. Tiger-Dillo — an oversized body with a condition

![Tiger-Dillo](https://cards.scryfall.io/normal/front/0/6/067bd117-04e6-410e-89c4-6d431d627751.jpg?1783904952)

*TLA · Creature — Cat Armadillo · Mana value 2 · Uncommon · 4/3*

| Dimension | Score | Why |
|---|---:|---|
| Baseline power | 4 | 4 + 3 = 7, above the 2-mana body threshold of 5 |
| Role value | 2 | Only the curve-filler role is detected |
| Synergy potential | 2 | No tracked mechanic signal or reviewed relationship |
| Context sensitivity | 3 | “Unless” is detected |
| **Oculus Index** | **3.0** | 4 × 0.50 + 2 × 0.30 + 2 × 0.20 |
| **Current grade** | **B+** | 71.2nd percentile in TLA |

The raw body looks excellent for two mana, so baseline power rises. But Tiger-Dillo cannot attack or block unless you control another creature with power 4 or greater. That restriction adds a context signal.

The model does *not* subtract baseline points because the condition is restrictive. It records the condition in context sensitivity. That separation is intentional, but it can make the index optimistic about a card whose condition is difficult to satisfy.

### 3. Glider Kids — a smaller body with evasion

![Glider Kids](https://cards.scryfall.io/normal/front/0/6/0613afb5-4cee-4132-8adf-404767ed8d07.jpg?1783905000)

*TLA · Creature — Human Pilot Ally · Mana value 3 · Common · 2/3*

| Dimension | Score | Why |
|---|---:|---|
| Baseline power | 3 | The 2/3 body is below the 3-mana benchmark, then Flying adds one |
| Role value | 3 | Curve filler plus evasion; evasion is the high-value role |
| Synergy potential | 2 | No tracked mechanic signal or reviewed relationship |
| Context sensitivity | 3 | “You may” appears in the scry reminder text |
| **Oculus Index** | **2.8** | 3 × 0.50 + 3 × 0.30 + 2 × 0.20 |
| **Current grade** | **B−** | 59.8th percentile in TLA |

Power and toughness establish the body benchmark. The normalized keyword list identifies Flying, which improves baseline power and suggests an evasion role.

There is also a known rough edge: the text scan sees “you may” in the reminder text for scry. It counts that phrase as context sensitivity even though the reminder explains a keyword action, not necessarily a meaningful deck-building condition. Better rules-text normalization is a worthwhile improvement.

### 4. Rescue Leopard — a role hidden behind a condition

![Rescue Leopard](https://cards.scryfall.io/normal/front/0/5/056136a8-84be-477c-b654-63238fb8236e.jpg?1783907357)

*TDM · Creature — Cat · Mana value 3 · Common · 4/2*

| Dimension | Score | Why |
|---|---:|---|
| Baseline power | 3 | 4 + 2 = 6, right on the 3-mana benchmark |
| Role value | 3 | Card advantage plus curve filler |
| Synergy potential | 2 | No tracked mechanic signal or reviewed relationship |
| Context sensitivity | 5 | “Whenever,” “you may,” and “if you” are detected |
| **Oculus Index** | **2.8** | 3 × 0.50 + 3 × 0.30 + 2 × 0.20 |
| **Current grade** | **B−** | 56.5th percentile in TDM |

Rescue Leopard lets you loot—discard a card, then draw a card—when it becomes tapped. The role classifier sees the draw effect and suggests card advantage. The context scanner sees several conditional phrases and gives it a high context-sensitivity score.

That 5 is not a penalty in the index. The index stays at 2.8 because context sensitivity is excluded. The card has a recognizable role, but how often that role matters depends on how you tap it and whether you want to discard.

### 5. Federation Outpost — a land with utility

![Federation Outpost](https://cards.scryfall.io/normal/front/0/2/02e368bd-ece8-4201-8d1a-4c5287d5cfee.jpg?1792632946)

*TRK · Land · Rare · No mana cost*

| Dimension | Score | Why |
|---|---:|---|
| Baseline power | 3 | No creature body or qualifying noncreature baseline rule |
| Role value | 3 | The text suggests ramp; modal is also detected |
| Synergy potential | 2 | No tracked mechanic signal or reviewed relationship |
| Context sensitivity | 4 | “Unless” and “choose one” are detected |
| **Oculus Index** | **2.8** | 3 × 0.50 + 3 × 0.30 + 2 × 0.20 |
| **Current grade** | **B** | 64th percentile in TRK |

Federation Outpost demonstrates why type and text both matter. It is a land, so the creature-body benchmark does not apply. Its tap ability produces mana, which triggers the ramp role suggestion. Its enters-untapped condition and choice of life gain or surveil contribute context signals.

Its rare rarity does not add anything. The same rules would apply if this card were common.

## What the current set curves tell us

We can use the same index to inspect how the model responds to cards at different mana values. This table shows the average Oculus Index for nonland cards at each mana value in three published sets.

These are **model-output summaries**, not a claim that one set is stronger or faster than another. The predictor does not model format speed, deck curve needs, or the value of having enough early plays. Sample sizes also get small at the top end.

| Mana value | TRK · n / average | TLA · n / average | TDM · n / average |
|---:|---:|---:|---:|
| 1 | 21 / **3.00** | 26 / **2.95** | 18 / **2.87** |
| 2 | 74 / **2.68** | 74 / **2.82** | 65 / **2.86** |
| 3 | 82 / **2.64** | 64 / **2.67** | 60 / **2.71** |
| 4 | 42 / **2.44** | 52 / **2.61** | 44 / **2.65** |
| 5 | 29 / **2.63** | 29 / **2.67** | 32 / **2.82** |
| 6 | 12 / **2.55** | 13 / **2.73** | 23 / **2.58** |

A few patterns are visible:

- **TRK has its strongest average at one mana**, followed by a broad middle-curve plateau and a noticeable dip at four mana.
- **TLA starts strong and gradually declines through four mana**, with a small recovery at five and six.
- **TDM is relatively even from one through five mana**, with its strongest average in that range at five mana.

The averages are close. That partly reflects the model's deliberately coarse 1–5 inputs and its 50/30/20 weighting. Many cards land on the same few index values. The useful signal is not a precise ranking of sets; it is a way to spot where the current rules consistently reward or miss certain kinds of cards.

For mana values 7 and above, the samples are too small to draw a useful comparison. A handful of cards can move an average substantially.

## How the letter grade is assigned

Once each card has an Oculus Index, Card Explorer calculates its percentile rank within the displayed card pool. Cards with tied index values share the midpoint rank for that tie.

The grade bands are:

| Percentile | Grade |
|---:|:---:|
| 97–100 | A+ |
| 90–96.9 | A |
| 80–89.9 | A− |
| 70–79.9 | B+ |
| 60–69.9 | B |
| 50–59.9 | B− |
| 40–49.9 | C+ |
| 30–39.9 | C |
| 20–29.9 | C− |
| Below 20 | D |

This is a relative scale. A card with an index of 2.8 can receive a different grade in another set because its position among the other cards changes. Expanding a draft environment with confirmed companion cards can also change percentiles. The underlying index may stay the same while the letter changes.

The grade is useful for quickly scanning a pool. The index and four dimensions are more useful when you want to understand the reason behind it.

## What the model does not know yet

The current implementation is narrower than a full Limited evaluator. It does not yet account for:

- How fast or slow the draft format is.
- Whether a deck needs more one-, two-, or three-mana plays.
- Colored-pip difficulty and reliable access to colors.
- Matchups, combat math, or the removal available in the set.
- Whether an archetype is open at the draft table.
- How many enablers or payoffs you actually drafted.
- Whether a card's condition is easy to meet in a typical game.
- The quality of a token, the size of a creature, or the value of a particular counter beyond the simple signals described above.

The engine also has known text-parsing limitations. It looks for phrases; it does not interpret Magic rules. Reminder text, unusual wording, alternate faces, and effects with important restrictions can produce imperfect suggestions.

Every current dimension is marked low confidence because these rules are experimental. Confidence describes certainty in the assessment, not the card's strength.

## Why keep the model this transparent?

The goal is not to hide a judgment inside a mysterious number. It is to make the judgment inspectable.

A card's baseline can be traced to its body, cost, keyword, or a high-impact effect. Its roles can be traced to specific text patterns. Synergy can be traced to explicit mechanic signals or reviewed relationships. Context sensitivity can be traced to the phrases that triggered it.

The Pick Index makes those dimensions easier to scan, and the percentile grade makes it easier to compare cards within the current pool. But the underlying dimensions remain available so a player can see *why* a card landed where it did—and where the model may be missing something.

That is the part we want to keep as the model evolves: a prediction that can be explained, challenged, tested, and improved without losing the reasoning behind it.

---

*Model and examples: `predictive-rules-0.1.0`, using the current published TRK, TLA, and TDM card artifacts. The website's letter grades are calculated from the displayed card pool and can change when that pool changes.*
