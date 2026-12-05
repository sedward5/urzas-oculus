---
title: "A Local-First Foundation for a Draft Companion"
description: "How Urza's Oculus began with a native macOS architecture, explicit draft state, and a commitment to deterministic, player-controlled assistance."
date: 2026-11-13T17:55:31Z
categories: ["Engineering"]
tags: ["Architecture", "Swift", "Local First"]
draft: false
---

Urza's Oculus started with a simple engineering question: what would it take to build a useful companion for a Magic: The Gathering Arena draft without turning the drafting experience over to a remote service?

That question shaped the architecture before it shaped the interface. The project is designed as a native macOS application. Its core responsibilities are separated so that screen capture, card recognition, draft history, reference data, and scoring can evolve without becoming one tightly coupled feature.

## Keep the core local and deterministic

The guiding constraints are deliberate:

- The active draft should not depend on a network connection.
- The core should not require a hosted model, paid API, or runtime cloud inference.
- The application may observe and advise, but it must never operate Arena or make a pick.
- A recommendation should be reproducible from the same state, data snapshot, and configuration.
- Uncertainty and missing information should remain visible.

These are architectural requirements, not marketing language. They influence where code lives, how data is stored, and what a feature is allowed to claim.

## Separate observation from authoritative state

The first application work established a ScreenCaptureKit prototype. It can discover shareable windows, suggest likely iPhone Mirroring targets, let the operator select a window, and capture still frames or a bounded sequence.

That is a capture feasibility milestone. It is not card recognition, and it is not a complete draft workflow.

In parallel, the Draft Engine gained an append-only event model. Pack observations, player picks, and corrections are represented as events. A deterministic reducer reconstructs the current draft state by replaying that history.

This separation matters. A future recognition system may suggest that a card is present, but an uncertain observation must not silently become a confirmed pick. Corrections add history rather than rewriting it.

## Build independent engines

The architecture separates several responsibilities:

- **CaptureEngine** observes a selected window and reports capture state.
- **RecognitionEngine** is the planned home for local OCR and card identification. It remains a placeholder until real capture evidence supports implementation.
- **DraftEngine** owns validated draft events and deterministic replay.
- **DataEngine** owns card identity, imported datasets, snapshots, and provenance.
- **ScoringEngine** owns the shared recommendation logic.

The shared core is intentionally independent of SwiftUI and app lifecycle. That makes it possible to test domain behavior with deterministic fixtures and reuse the same implementation in command-line tools and the macOS application.

## Be precise about what exists

The project steering documents distinguish implemented foundations from the integrated companion still being built. A working capture prototype does not prove that real pack contents can be read. A draft-event model does not prove that a complete draft can be recovered from a recording.

That distinction is part of the product's trust model. Each stage needs evidence before the next stage depends on it.

The initial architecture and capture work are recorded in [the project history](https://github.com/sedward5/urzas-oculus/pulls?q=is%3Apr+is%3Amerged). The durable constraints and current implementation boundaries live in [Project Steering](https://github.com/sedward5/urzas-oculus/blob/main/docs/PROJECT_STEERING.md), [Architecture](https://github.com/sedward5/urzas-oculus/blob/main/docs/ARCHITECTURE.md), and the [Roadmap](https://github.com/sedward5/urzas-oculus/blob/main/docs/ROADMAP.md).

The result is a foundation that can grow in stages without compromising player control, reproducibility, or clarity about what has actually been validated.
