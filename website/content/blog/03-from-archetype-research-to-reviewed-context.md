---
title: "From Archetype Research to Reviewed Card Context"
description: "Why Urza's Oculus separates official Limited design intent, reviewed card relationships, draft behavior, and actual game performance."
date: 2026-11-22T19:38:57Z
categories: ["Research"]
tags: ["Archetypes", "Card Catalog", "Evidence"]
draft: false
---

Limited sets are often presented through archetypes: color pairs, clans, themes, signposts, and featured cards. Those descriptions are useful, but they are not the same thing as evidence that a strategy performs well or that a lane is open at a particular draft table.

Urza's Oculus began building an explicit research layer to keep those ideas connected without treating them as interchangeable.

## Start with the publisher's source material

The first archetype work gathered official Wizards prerelease and Limited guides. The acquisition workflow preserves the article URL and source evidence, including overview images where available.

That material is useful but inconsistent. Article headings do not always map cleanly to the actual set taxonomy. Some sets have overlapping two-color themes alongside three-color clans. Some guides name a handful of featured cards without describing a complete archetype card pool.

For that reason, automated extraction produces candidates and evidence. It does not silently define the taxonomy.

## Review the taxonomy explicitly

The project added a manually reviewed archetype catalog. It records the names, color identities, and concise summaries supported by official set materials.

The catalog deliberately represents different structures rather than forcing every set into ten two-color pairs. For example, Tarkir: Dragonstorm has five three-color clans and five overlapping two-color themes. Those are separate dimensions, not competing interpretations of one list.

The source image, URL, dimensions, checksum, and attribution are retained where available. This makes the published reference traceable to the source that informed it.

## Give card relationships a clear meaning

The reviewed card catalog began with cards explicitly named in the official guides. Relationships are only recorded when the source connects a card to an archetype.

Oculus uses editorial role labels such as:

- **Signpost:** a card that clearly communicates an archetype's identity.
- **Enabler:** a card that helps a strategy function.
- **Payoff:** a card that rewards the strategy's setup.
- **Supporting:** a card that contributes without defining the plan.

These labels describe how the card relates to the strategy. They are not official Wizards terminology, and they are not claims about empirical strength.

The catalog is enriched with Scryfall printing identity and display metadata. Exact set and card identity are validated before metadata is accepted. The relationship itself remains grounded in the reviewed source.

## Keep four kinds of evidence separate

The project treats these as different questions:

1. **Published design intent:** what the set's official materials say an archetype is trying to do.
2. **Reviewed card context:** which explicitly sourced cards are associated with that plan.
3. **Draft behavior:** what players pick, pass, or wheel in actual draft data.
4. **Game performance:** how cards and decks perform in observed games.

A signpost card can help explain a strategy. It cannot, by itself, prove that a lane is open. A card's inclusion in a guide does not establish that it is powerful. And a strong historical result does not prove that a particular seat can draft the same deck.

This separation is now a project steering rule. It prevents a useful reference catalog from becoming an unsupported recommendation engine.

The work is traceable through the [archetype acquisition prototype](https://github.com/sedward5/urzas-oculus/pull/35), [reviewed taxonomy](https://github.com/sedward5/urzas-oculus/pull/36), [image provenance](https://github.com/sedward5/urzas-oculus/pull/37), [set-specific pages](https://github.com/sedward5/urzas-oculus/pull/38), [reviewed card catalog](https://github.com/sedward5/urzas-oculus/pull/39), and [shared card presentation](https://github.com/sedward5/urzas-oculus/pull/41).

The goal is not to make every card fit a tidy taxonomy. It is to make each relationship understandable, sourced, and appropriately limited.
