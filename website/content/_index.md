---
title: "Urza's Oculus"
description: "A native macOS draft companion project with explainable card metrics and reproducible public data."
---

Urza's Oculus is an experiment in making draft decisions easier to understand.

The long-term goal is to bring reliable draft history, card and format data, and explainable recommendations into one native macOS companion. The current downloadable app remains an early capture prototype—not an automatic draft tracker or pick advisor.

**The goal is clarity, not autopilot.** Oculus is being built to help players understand the shape of a draft while keeping every decision theirs.

## Explore the evidence

The [Card Explorer](/cards/) now presents the project's published card metrics. Oculus predictive dimensions are experimental rules-based assessments. 17Lands values are observed statistics from named public dataset scopes. They are intentionally separate: each source has its own within-set comparative grade, no cross-source grade is calculated, missing values are never treated as zero, and copy-weighted GIH counts are not independent game samples.

Read [how to interpret the metrics](/pages/about/) and explore the [Sets](/archetypes/).

## An instrument for better-informed picks

<div class="feature-grid">
  <article class="feature">
    <span class="feature-mark">01</span>
    <h3>Observe the draft</h3>
    <p>The current prototype explores window-scoped capture from the Arena experience through iPhone Mirroring. Pack recognition and draft-history tracking are future work.</p>
  </article>
  <article class="feature">
    <span class="feature-mark">02</span>
    <h3>Understand the evidence</h3>
    <p>Versioned card, format, and recommendation data pipelines preserve source provenance, cutoffs, confidence, coverage, and limitations.</p>
  </article>
  <article class="feature">
    <span class="feature-mark">03</span>
    <h3>Keep the player in control</h3>
    <p>The intended companion offers deterministic, explainable guidance without automating picks or interacting with Arena.</p>
  </article>
</div>

## Built with care

<div class="status-panel">
  <div class="status-eyebrow">Development status</div>
  <h3>Phase 0 · Real-world capture validation</h3>
  <p>The macOS prototype can discover windows, capture a selected window, and collect a short sequence of frames. OCR, card recognition, persistent draft tracking, and live recommendations are not yet implemented.</p>
  <a class="text-link" href="{{< relref "pages/about.md" >}}">Read about the project and its roadmap <span aria-hidden="true">→</span></a>
</div>
