---
title: "Building a Trustworthy Limited Data Foundation"
description: "How Urza's Oculus acquires Scryfall and 17Lands data, preserves card identity, and validates streaming metric imports."
date: 2026-11-19T22:15:11Z
categories: ["Data Engineering"]
tags: ["Scryfall", "17Lands", "Data Provenance"]
draft: false
---

A draft companion is only as useful as the information it can trust. Before a card can be compared with another card, the system needs to know exactly which printing it represents and where every metric came from.

The early Data Engine work focused on those fundamentals: stable identity, local storage, explicit dataset snapshots, and reproducible imports from public sources.

## Card identity is more than a name

Scryfall provides the card catalog and printing-level metadata. The local reference store keeps several identifiers distinct:

- **Scryfall ID** identifies a specific printing.
- **Oracle ID** connects printings that share the same underlying card.
- **Arena ID** identifies the card representation used by Arena.

Those identifiers are related, but they are not interchangeable. A card name alone is not a safe join key. The same card can appear in multiple sets, and multi-face cards introduce additional naming and identity details.

The importer uses a streaming JSON Lines path for the large Scryfall catalog and stores reference records in SQLite. This keeps memory use bounded and makes local lookups practical.

## Treat 17Lands as source data, not a magic endpoint

The project uses public 17Lands game and draft archives. Acquisition records the exact source URL, upstream update time, local acquisition time, and snapshot identity.

The archives are compressed CSV files. The importer streams their contents rather than requiring the entire expanded dataset in memory. Game and draft data are separate inputs with different meanings:

- Game data supports performance observations such as games-in-hand win rate and play rate.
- Draft data supports pick-behavior observations such as ALSA and ATA.

The two streams are not interchangeable. A recommendation that requires both must verify that the inputs belong to a compatible dataset scope and snapshot.

## Validate semantics, not just parsing

A parser can successfully read a file and still calculate the wrong thing. The project therefore added independent Python reference calculations and controlled fixtures alongside the Swift implementation.

That work exposed practical edge cases: real archives use zero-based pack and pick indexes; gzip files can contain concatenated members; pack contents change as cards wheel; duplicate copies affect counts; and some archive rows do not provide complete pack context.

The importer was instrumented with row and pick counters so that totals could be compared at meaningful boundaries. The HOB PremierDraft archive became a repeatable validation target.

The replay archive was also examined as a separate source of structural evidence. Its audit compared game keys and deck-related counts. It did not automatically declare every game valid or change production metrics.

## Preserve uncertainty and known limitations

The data contract keeps missing values missing. It does not turn absent observations into zeroes. Counts travel with rates, and each result retains its source scope.

One important limitation remains explicit: the public game CSV does not provide a documented whole-game eligibility flag that reproduces every upstream exclusion rule. The importer does not claim exact 17Lands parity where that rule cannot be established defensibly.

This is the difference between a metric pipeline and a trustworthy metric pipeline. The latter records what it knows, what it does not know, and how another person can reproduce the calculation.

The implementation history includes the [local Scryfall and 17Lands foundation](https://github.com/sedward5/urzas-oculus/pull/8), [public archive acquisition](https://github.com/sedward5/urzas-oculus/pull/9), [streaming ingestion](https://github.com/sedward5/urzas-oculus/pull/10), [game metrics](https://github.com/sedward5/urzas-oculus/pull/11), [draft metrics](https://github.com/sedward5/urzas-oculus/pull/12), and the [replay and metric-semantics audits](https://github.com/sedward5/urzas-oculus/pull/22).

The durable rules are documented in [Project Steering](https://github.com/sedward5/urzas-oculus/blob/main/docs/PROJECT_STEERING.md) and the [workflow runbook](https://github.com/sedward5/urzas-oculus/blob/main/docs/WORKFLOWS.md).
