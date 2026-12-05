(() => {
  const readJSON = (id, fallback) => {
    const element = document.getElementById(id);
    if (!element?.textContent) return fallback;
    try { return JSON.parse(element.textContent); }
    catch (error) { console.error(`Card Explorer: invalid JSON in #${id}`, error); return fallback; }
  };
  const payload = readJSON("card-explorer-data", []);
  const cards = Array.isArray(payload) ? payload : Array.isArray(payload?.data) ? payload.data : Array.isArray(payload?.cards) ? payload.cards : [];
  const scorePayload = readJSON("card-explorer-scores", {});
  const scores = scorePayload && typeof scorePayload === "object" && !Array.isArray(scorePayload) ? scorePayload : {};
  const provenance = readJSON("card-explorer-provenance-data", {});
  const provenanceElement = document.getElementById("card-explorer-provenance");
  const primarySetCode = document.getElementById("card-explorer-grid")?.dataset.primarySet || "";
  if (provenanceElement) {
    const details = [];
    if (provenance.predictive) details.push(`Oculus model ${provenance.predictive.modelVersion} · cutoff ${provenance.predictive.cutoff}`);
    else details.push("Oculus predictions unavailable");
    if (provenance.observed) {
      const scope = provenance.observed.scope || {};
      details.push(`17Lands ${scope.eventType || "event unknown"} · ${scope.userGroup || "population unknown"} · snapshot ${provenance.observed.snapshotID}`);
    } else details.push("17Lands observations unavailable for this set/scope");
    const reconciliation = provenance.reconciliation || {};
    if (reconciliation.joinedCount != null) {
      const faceMatches = Number(reconciliation.faceNameJoinedCount || 0);
      details.push(`17Lands name reconciliation: ${reconciliation.joinedCount} unique same-set matches${faceMatches ? ` · ${faceMatches} face-name matches` : ""}`);
    }
    const environmentReconciliation = provenance.environmentReconciliation || {};
    if (Number(environmentReconciliation.joinedRecordCount || 0) > 0) {
      details.push("17Lands environment reconciliation: " + environmentReconciliation.joinedRecordCount + " companion identities · " + (environmentReconciliation.joinedPrintingCount || 0) + " eligible printings");
    }
    const environment = provenance.environment || {};
    if (environment.sets?.length) {
      const companions = environment.sets.map(set => `${set.code} ${set.includedCardCount}/${set.catalogCardCount}`).join(" · ");
      details.push(`Expanded draft environment ${environment.primarySetCode}: ${companions} eligible companion cards`);
    }
    provenanceElement.textContent = details.join(" · ");
  }

  const grid = document.getElementById("card-explorer-grid");
  const status = document.getElementById("card-explorer-status");
  if (!grid || !status) return;
  const ids = ["card-search", "card-color", "card-type", "card-rarity", "card-mv", "card-sort", "scored-only"].map(id => document.getElementById(id));
  const [query, color, type, rarity, mv, sort, scoredOnly] = ids;
  if (ids.some(element => !element)) { status.textContent = "Card Explorer controls could not be initialized."; return; }

  const rarityOrder = { common: 0, uncommon: 1, rare: 2, mythic: 3 };
  const getScore = card => scores[card.id] || {};
  const colors = card => card.colors || card.color_identity || [];
  const image = card => card.image_uris?.normal || card.card_faces?.[0]?.image_uris?.normal || card.image_uris?.small || card.card_faces?.[0]?.image_uris?.small || "";
  const manaCost = card => card.mana_cost || card.card_faces?.[0]?.mana_cost || "";
  const manaSymbols = cost => {
    const symbols = String(cost || "").match(/\\{[^}]+\\}/g) || [];
    return symbols.map(symbol => {
      const filename = symbol.slice(1, -1).toUpperCase().replace(/\\//g, "");
      if (!/^[A-Z0-9]+$/.test(filename)) return esc(symbol);
      return `<img class="mana-symbol explorer-mana-symbol" src="https://svgs.scryfall.io/card-symbols/${filename}.svg" alt="${esc(symbol)}" title="${esc(symbol)}" loading="lazy" decoding="async">`;
    }).join("");
  };
  const raritySymbol = card => {
    const rarity = String(card.rarity || "").toLowerCase();
    const set = String(card.set || primarySetCode).toLowerCase();
    if (!/^[a-z0-9]{2,6}$/.test(set)) return `<span class="explorer-rarity-label" data-rarity="${esc(rarity)}">${esc(rarity || "—")}</span>`;
    return `<img class="explorer-rarity-symbol" data-rarity="${esc(rarity)}" src="https://svgs.scryfall.io/sets/${set}.svg" alt="${esc(rarity || "rarity")} set symbol" title="${esc(rarity || "rarity")}" loading="lazy" decoding="async">`;
  };
  const esc = value => String(value ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
  const percent = value => value == null ? null : (Number(value) * 100).toFixed(1) + "%";
  const predictiveIndex = score => {
    const p = score.predictive || {};
    const values = [p.baselinePower?.value, p.roleValue?.value, p.synergyPotential?.value];
    if (values.some(value => !Number.isFinite(Number(value)))) return null;
    // A transparent, experimental blend: baseline power 50%, role 30%, synergy 20%.
    return (Number(values[0]) * .5 + Number(values[1]) * .3 + Number(values[2]) * .2);
  };
  const observedIndex = score => {
    const value = score.observed?.regularizedGIHWinRate;
    return value == null || !Number.isFinite(Number(value)) ? null : Number(value);
  };
  const percentileRanks = entries => {
    const sorted = entries.filter(entry => entry.value != null).sort((a,b) => a.value - b.value);
    const ranks = new Map();
    for (let i = 0; i < sorted.length;) {
      let end = i;
      while (end + 1 < sorted.length && sorted[end + 1].value === sorted[i].value) end++;
      const percentile = sorted.length === 1 ? 100 : ((i + end) / 2) / (sorted.length - 1) * 100;
      for (let j = i; j <= end; j++) ranks.set(sorted[j].id, percentile);
      i = end + 1;
    }
    return ranks;
  };
  const oculusValues = cards.map(card => ({id:card.id, value:predictiveIndex(getScore(card))}));
  const landsValues = cards.map(card => ({id:card.id, value:observedIndex(getScore(card))}));
  const oculusRanks = percentileRanks(oculusValues);
  const landsRanks = percentileRanks(landsValues);
  const gradeFor = percentile => {
    if (percentile == null) return "—";
    if (percentile >= 97) return "A+";
    if (percentile >= 90) return "A";
    if (percentile >= 80) return "A−";
    if (percentile >= 70) return "B+";
    if (percentile >= 60) return "B";
    if (percentile >= 50) return "B−";
    if (percentile >= 40) return "C+";
    if (percentile >= 30) return "C";
    if (percentile >= 20) return "C−";
    return "D";
  };
  const getGrade = (card, source) => gradeFor((source === "oculus" ? oculusRanks : landsRanks).get(card.id));
  const gradeRank = grade => ({ "A+":10, "A":9, "A−":8, "B+":7, "B":6, "B−":5, "C+":4, "C":3, "C−":2, "D":1, "—":0 }[grade] ?? 0);

  function sourcePanel(card, source) {
    const score = getScore(card), p = score.predictive || {}, o = score.observed || {};
    if (source === "oculus") {
      const value = predictiveIndex(score), grade = getGrade(card, source);
      if (value == null) return `<section class="score-column"><div class="score-column-heading"><button class="score-source-icon" type="button" aria-label="Oculus Pick Index: experimental blend of baseline power, role value, and synergy potential. Grades are relative to the displayed card pool and do not account for your draft pool."><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.5 14.2 9.8 20.5 12l-6.3 2.2L12 20.5l-2.2-6.3L3.5 12l6.3-2.2L12 3.5Z M19 2l.8 2.2L22 5l-2.2.8L19 8l-.8-2.2L16 5l2.2-.8L19 2Z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg><span class="metric-tooltip" role="tooltip"><strong>Oculus Pick Index</strong>Experimental blend of baseline power (50%), role value (30%), and synergy potential (20%). A+ through D are percentile bands relative to the displayed card pool; they do not account for your draft pool.</span></button><strong class="score-grade">—</strong></div><p class="score-unavailable">No Oculus prediction</p></section>`;
      const bestFit = Array.isArray(p.archetypeFits) && p.archetypeFits.length ? Math.max(...p.archetypeFits.map(item => Number(item.value || 0))) : null;
      const metric = (label, item) => item ? `<div><dt>${label}</dt><dd>${item.value}/5 <small>${esc(item.confidence || "")}</small></dd></div>` : "";
      return `<section class="score-column"><div class="score-column-heading"><button class="score-source-icon" type="button" aria-label="Oculus Pick Index: experimental intrinsic assessment from baseline power, role value, and synergy potential. Relative to cards in this set; does not account for your draft pool."><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.5 14.2 9.8 20.5 12l-6.3 2.2L12 20.5l-2.2-6.3L3.5 12l6.3-2.2L12 3.5Z M19 2l.8 2.2L22 5l-2.2.8L19 8l-.8-2.2L16 5l2.2-.8L19 2Z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg><span class="metric-tooltip" role="tooltip"><strong>Oculus Pick Index</strong>Experimental blend of baseline power (50%), role value (30%), and synergy potential (20%). Relative to this set; it does not account for your draft pool.</span></button><strong class="score-grade">${grade}</strong><span class="score-index">${value.toFixed(2)}/5</span></div><dl>${metric("Baseline",p.baselinePower)}${metric("Role",p.roleValue)}${metric("Synergy",p.synergyPotential)}${metric("Context",p.contextSensitivity)}${bestFit == null ? "" : `<div><dt>Best archetype fit</dt><dd>${bestFit}/5</dd></div>`}</dl></section>`;
    }
    const value = observedIndex(score), grade = getGrade(card, source);
    if (value == null) return `<section class="score-column observed"><div class="score-column-heading"><button class="score-source-icon" type="button" aria-label="17Lands Pick Index: relative rank by regularized games-in-hand win rate in this set. Grades are percentile bands, not draft-context recommendations."><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19.5h16M5 17V5m1 10 4-4 3 2 5-6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="18" cy="7" r="1.5" fill="currentColor"/></svg><span class="metric-tooltip" role="tooltip"><strong>17Lands Pick Index</strong>Relative rank by regularized games-in-hand win rate. A+ through D are percentile bands relative to the displayed card pool; historical results are not a draft-context recommendation.</span></button><strong class="score-grade">—</strong></div><p class="score-unavailable">No 17Lands observations</p></section>`;
    const count = o.gamesInHandCount == null ? "" : `${Number(o.gamesInHandCount).toLocaleString()} GIH copies`;
    return `<section class="score-column observed"><div class="score-column-heading"><button class="score-source-icon" type="button" aria-label="17Lands Pick Index: relative rank by regularized games-in-hand win rate in this set's published dataset. Historical outcomes, not a draft-context recommendation."><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19.5h16M5 17V5m1 10 4-4 3 2 5-6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="18" cy="7" r="1.5" fill="currentColor"/></svg><span class="metric-tooltip" role="tooltip"><strong>17Lands Pick Index</strong>Relative rank by regularized games-in-hand win rate for this set's published event and population. Historical outcomes, not a draft-context recommendation.</span></button><strong class="score-grade">${grade}</strong><span class="score-index">${percent(value)} GIH</span></div><dl><div><dt>Raw GIH</dt><dd>${percent(o.rawGIHWinRate) || "—"}</dd></div><div><dt>Sample</dt><dd>${count || "—"}</dd></div>${o.pickCount == null ? "" : `<div><dt>Draft picks</dt><dd>${Number(o.pickCount).toLocaleString()}</dd></div>`}</dl></section>`;
  }

  const scoreKeys = { predictive: "baselinePower", role: "roleValue", synergy: "synergyPotential", archetype: "archetypeFits", context: "contextSensitivity", gih: "regularizedGIHWinRate", rawgih: "rawGIHWinRate", sample: "gamesInHandCount" };
  function render() {
    let filtered = cards.filter(card => {
      const text = `${card.name || ""} ${card.oracle_text || ""} ${(card.card_faces || []).map(face => face.oracle_text || "").join(" ")}`.toLowerCase();
      const c = colors(card);
      if (query.value && !text.includes(query.value.toLowerCase())) return false;
      if (color.value === "C" && c.length) return false;
      if (color.value === "M" && c.length < 2) return false;
      if (color.value && color.value !== "C" && color.value !== "M" && !c.includes(color.value)) return false;
      if (type.value && !(card.type_line || "").toLowerCase().includes(type.value.toLowerCase())) return false;
      if (rarity.value && card.rarity !== rarity.value) return false;
      if (mv.value && (mv.value === "5" ? Number(card.mana_value) < 5 : Number(card.mana_value) !== Number(mv.value))) return false;
      if (scoredOnly.checked && !Object.keys(getScore(card)).length) return false;
      return true;
    });
    filtered.sort((a,b) => {
      if (sort.value === "mv") return Number(a.mana_value || 0) - Number(b.mana_value || 0) || a.name.localeCompare(b.name);
      if (sort.value === "rarity") return (rarityOrder[a.rarity] ?? 9) - (rarityOrder[b.rarity] ?? 9) || a.name.localeCompare(b.name);
      if (sort.value === "oculusGrade") return gradeRank(getGrade(b,"oculus")) - gradeRank(getGrade(a,"oculus")) || (predictiveIndex(getScore(b)) ?? -1) - (predictiveIndex(getScore(a)) ?? -1) || a.name.localeCompare(b.name);
      if (sort.value === "landsGrade") return gradeRank(getGrade(b,"lands")) - gradeRank(getGrade(a,"lands")) || (observedIndex(getScore(b)) ?? -1) - (observedIndex(getScore(a)) ?? -1) || a.name.localeCompare(b.name);
      const key = scoreKeys[sort.value];
      if (!key) return a.name.localeCompare(b.name);
      const value = card => {
        const score = getScore(card);
        if (["predictive","role","synergy","archetype","context"].includes(sort.value)) {
          const item = score.predictive?.[key];
          return sort.value === "archetype" && Array.isArray(item) ? item.reduce((max, entry) => Math.max(max, Number(entry.value ?? -1)), -1) : Number(item?.value ?? -1);
        }
        return Number(score.observed?.[key] ?? -1);
      };
      return value(b) - value(a) || a.name.localeCompare(b.name);
    });
    const poolLabel = provenance.environment?.sets?.length ? "the expanded draft environment" : "this set";
    status.textContent = cards.length ? `${filtered.length} cards shown · Grades are relative to ${poolLabel} and rank the two sources independently.` : "Card data is unavailable for this set.";
    grid.innerHTML = filtered.map(card => {
      const img = image(card), c = colors(card).join("") || "Colorless", faces = card.card_faces || [];
      const sourceSet = String(card.set || primarySetCode).toUpperCase();
      const sourceLabel = sourceSet && sourceSet !== primarySetCode ? ` · ${esc(sourceSet)} companion` : "";
      const oracle = (card.oracle_text || faces[0]?.oracle_text || "").replace(/\n/g, " ").slice(0, 150);
      return `<article class="explorer-card"><div class="explorer-card-image">${img ? `<img loading="lazy" src="${esc(img)}" alt="${esc(card.name)} card">` : ""}</div><div class="explorer-card-body"><h2>${esc(card.name)}</h2><div class="explorer-card-meta"><span class="explorer-mana-cost" aria-label="Mana cost">${manaSymbols(manaCost(card)) || '<span class="explorer-no-cost">—</span>'}</span><span class="explorer-card-rarity" aria-label="Rarity">${raritySymbol(card)}</span>${sourceLabel}</div><p class="explorer-oracle">${esc(oracle)}</p></div><div class="score-columns">${sourcePanel(card,"oculus")}${sourcePanel(card,"lands")}</div></article>`;
    }).join("");
    grid.querySelectorAll(".explorer-rarity-symbol").forEach(symbol => {
      symbol.addEventListener("error", () => {
        const fallback = document.createElement("span");
        fallback.className = "explorer-rarity-label";
        fallback.textContent = symbol.title || "rarity";
        symbol.replaceWith(fallback);
      }, { once: true });
    });
  }
  ids.forEach(element => { element.addEventListener("input", render); element.addEventListener("change", render); });
  render();
})();
