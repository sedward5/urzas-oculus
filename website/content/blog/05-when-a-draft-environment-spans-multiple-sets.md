---
title: "When One Draft Environment Spans Multiple Sets"
description: "How Urza's Oculus handles cross-set printings, companion catalogs, and 17Lands identity reconciliation without mixing incompatible data."
date: 2026-12-05T19:29:20Z
categories: ["Data Engineering"]
tags: ["Draft Environments", "Scryfall", "17Lands", "Identity"]
draft: false
---

A set code is a useful catalog boundary. It is not always the boundary of a real draft environment.

Special Guests, bonus sheets, and companion products can introduce cards from other printings into a draft format. A card may appear in a 17Lands draft record under its familiar name while Scryfall identifies the printing with a different set code.

Treating every set code as a separate draft format would miss those cards. Simply merging every nearby catalog would be worse: it would add cards that were never actually part of the environment and could attach observations from the wrong format.

The SOS, SOA, and SPG work became a practical test of how to handle that distinction.

## Start with identity reconciliation

The first step was a diagnostic reconciliation report. It compares 17Lands card names with acquired Scryfall catalogs, including front-face names for multi-face cards.

The report preserves every original metric record. It resolves an Oracle identity when the evidence is unique, and a specific printing only when exactly one candidate remains. Ambiguous and unmatched records stay visible.

Crucially, reconciliation does not rewrite importer joins or mutate the observed metrics. It is a reviewable explanation of what could be connected, not permission to silently change the underlying data.

## Make environment membership explicit

The incremental expansion workflow accepts a primary draft set and companion set codes chosen by the operator. It acquires only missing Scryfall catalogs and generates the companion predictive artifacts. It does not redownload 17Lands archives or rebuild the primary set's observed metrics.

A provenance-backed environment manifest records the relationship. Later refinement added card-level membership: only identity-resolved companion printings actually represented in the primary format's 17Lands records are eligible for inclusion in the expanded Card Explorer.

This is stricter than adding every card from a companion catalog. The full catalog can remain available for reference and prediction generation, while the manifest identifies the subset observed in the primary environment.

## Preserve each card's own identity

The expanded Card Explorer keeps each printing under its real Scryfall set code. It loads predictive scores from the artifact belonging to that printing.

Observed metrics require more care. A companion set's own 17Lands observations may describe a different draft format. Those values are therefore not copied into the primary environment's display. The primary set's observed metrics remain attached to the primary format.

That gives the interface a useful combined catalog without pretending that every metric was measured in the same environment.

## Make reconciliation understand the confirmed environment

The final Ops refinement addressed a stale warning. The original SOS reconciliation had 72 unmatched names. Once the expanded environment confirmed SOA and SPG membership, all 72 names matched the confirmed companion identities.

Ops now distinguishes those environment-resolved records from genuinely unresolved gaps while preserving the original reconciliation counts. Candidate discovery alone is not enough; only confirmed membership can resolve the warning.

## The principle

Cross-set support is not a license to merge datasets indiscriminately. It is a way to represent the actual draft environment while retaining the provenance and identity of every printing.

For SOS, the result is a primary catalog enriched with the confirmed SOA and SPG printings that actually appeared in the format. The model remains explicit, testable, and conservative when the evidence is incomplete.

The implementation is documented in [persistent card reconciliation](https://github.com/sedward5/urzas-oculus/pull/141), [incremental environment expansion](https://github.com/sedward5/urzas-oculus/pull/143), [confirmed card-level membership](https://github.com/sedward5/urzas-oculus/pull/148), [expanded Card Explorer support](https://github.com/sedward5/urzas-oculus/pull/150), and [environment-aware Ops reconciliation](https://github.com/sedward5/urzas-oculus/pull/151).

This approach should also make future bonus-sheet and cross-format cases easier to reason about. Each one still needs evidence, explicit membership, and a clear decision about which observations belong to which environment.
