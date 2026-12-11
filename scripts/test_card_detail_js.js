#!/usr/bin/env node
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("website/static/js/card-detail.js", "utf8");

function harness({ set = "", fetchImpl }) {
  const listeners = {};
  const dialogListeners = {};
  const dialog = {
    open: false,
    showModal() { this.open = true; },
    close() { this.open = false; },
    addEventListener(name, callback) { dialogListeners[name] = callback; }
  };
  const content = { innerHTML: "" };
  const title = { textContent: "" };
  const trigger = {
    dataset: { cardName: "Example Card", cardSet: set, cardId: "" },
    querySelector() { return null; },
    focus() {}
  };
  const document = {
    getElementById(id) {
      return id === "card-detail-dialog" ? dialog :
        id === "card-detail-content" ? content :
        id === "card-detail-title" ? title : null;
    },
    addEventListener(name, callback) { listeners[name] = callback; }
  };
  const context = {
    document,
    window: { location: { origin: "https://preview.example.test" } },
    URL,
    fetch: fetchImpl,
    console
  };
  vm.runInNewContext(source, context, { filename: "card-detail.js" });
  return {
    content, title, dialog, trigger,
    async clickCard() {
      listeners.click({
        target: { closest(selector) { return selector === ".card-detail-trigger" ? trigger : null; } },
        preventDefault() {}
      });
      await new Promise(resolve => setTimeout(resolve, 0));
    }
  };
}

(async () => {
  const payload = {
    models: { predictive: { modelVersion: "test-0.2" } },
    cards: {
      "card-1": {
        name: "Example Card",
        grades: { oculus: "A", oculusIndex: 4.1, oculusPercentile: 95, lands: "B", landsIndex: 0.57, landsPercentile: 75 },
        score: { predictive: { modelVersion: "test-0.2" }, observed: { regularizedGIHWinRate: 0.57 } },
        matches: []
      }
    }
  };
  const success = harness({
    fetchImpl: async url => ({
      ok: true, status: 200,
      async json() {
        return String(url).endsWith("/index.json")
          ? { cards: { "example card": [{ set: "ABC", id: "card-1", setName: "Example Set" }] } }
          : payload;
      }
    })
  });
  await success.clickCard();
  assert.match(success.content.innerHTML, /A/);
  assert.match(success.content.innerHTML, /B/);
  assert.match(success.content.innerHTML, /4\.1/);

  const explicitSetFailure = harness({
    set: "ABC",
    fetchImpl: async () => ({ ok: false, status: 404 })
  });
  await explicitSetFailure.clickCard();
  assert.match(explicitSetFailure.content.innerHTML, /HTTP 404/);
  assert.doesNotMatch(explicitSetFailure.content.innerHTML, /add.*set.*shortcode/i);

  process.stdout.write("Card detail browser-runtime smoke tests passed.\n");
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
