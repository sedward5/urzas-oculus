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
  if (provenanceElement) {
    const details = [];
    if (provenance.predictive) details.push(`Predictive model ${provenance.predictive.modelVersion} · cutoff ${provenance.predictive.cutoff}`);
    else details.push("Predictive artifact unavailable");
    if (provenance.observed) {
      const scope = provenance.observed.scope || {};
      details.push(`17Lands ${scope.eventType || "event unknown"} · ${scope.userGroup || "population unknown"} · snapshot ${provenance.observed.snapshotID}`);
    } else details.push("17Lands observations unavailable for this set/scope");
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
  const esc = value => String(value ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
  const percent = value => value == null ? null : (Number(value) * 100).toFixed(1) + "%";
  function scoreLine(card) {
    const score = getScore(card), p = score.predictive || {}, o = score.observed || {}, values = [];
    if (p.baselinePower) values.push(`Oculus baseline ${p.baselinePower.value}/5 · ${p.baselinePower.confidence}`);
    if (p.roleValue) values.push(`Role ${p.roleValue.value}/5`);
    if (p.synergyPotential) values.push(`Synergy ${p.synergyPotential.value}/5`);
    if (o.regularizedGIHWinRate != null) values.push(`17L GIH ${percent(o.regularizedGIHWinRate)}`);
    if (o.rawGIHWinRate != null) values.push(`Raw GIH ${percent(o.rawGIHWinRate)}`);
    if (o.gamesInHandCount != null) values.push(`${Number(o.gamesInHandCount).toLocaleString()} copy observations`);
    return values.length ? values.join(" · ") : "Metrics not published for this printing";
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
    status.textContent = cards.length ? `${filtered.length} cards shown · Independent evidence sources; missing values are never treated as zero.` : "Card data is unavailable for this set.";
    grid.innerHTML = filtered.map(card => {
      const img = image(card), c = colors(card).join("") || "Colorless", faces = card.card_faces || [];
      const oracle = (card.oracle_text || faces[0]?.oracle_text || "").replace(/\n/g, " ").slice(0, 150);
      const has = Object.keys(getScore(card)).length > 0;
      return `<article class="explorer-card"><div class="explorer-card-image">${img ? `<img loading="lazy" src="${esc(img)}" alt="${esc(card.name)} card">` : ""}</div><div class="explorer-card-body"><h2>${esc(card.name)}</h2><div class="explorer-card-meta">${esc(card.mana_cost || faces[0]?.mana_cost || "")} · MV ${esc(card.mana_value ?? "—")} · ${esc(c)} · ${esc(card.rarity || "")}</div><p class="explorer-oracle">${esc(oracle)}</p><p class="explorer-score">${esc(scoreLine(card))}</p><span class="explorer-score-status">${has ? "Canonical metrics available" : "No score data for this printing"}</span></div></article>`;
    }).join("");
  }
  ids.forEach(element => { element.addEventListener("input", render); element.addEventListener("change", render); });
  render();
})();
