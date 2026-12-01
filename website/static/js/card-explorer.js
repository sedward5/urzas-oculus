(() => {
  const readJSON = (id, fallback) => {
    const element = document.getElementById(id);
    if (!element?.textContent) return fallback;
    try {
      return JSON.parse(element.textContent);
    } catch (error) {
      console.error(`Card Explorer: invalid JSON in #${id}`, error);
      return fallback;
    }
  };

  const cardsPayload = readJSON("card-explorer-data", []);
  const cards = Array.isArray(cardsPayload)
    ? cardsPayload
    : Array.isArray(cardsPayload?.data)
      ? cardsPayload.data
      : Array.isArray(cardsPayload?.cards)
        ? cardsPayload.cards
        : [];
  const scoresPayload = readJSON("card-explorer-scores", {});
  const scores = scoresPayload && typeof scoresPayload === "object" && !Array.isArray(scoresPayload)
    ? scoresPayload
    : {};
  const grid = document.getElementById("card-explorer-grid");
  const status = document.getElementById("card-explorer-status");
  if (!grid || !status) return;

  const ids = ["card-search", "card-color", "card-type", "card-rarity", "card-mv", "card-sort", "scored-only"]
    .map((id) => document.getElementById(id));
  const [query, color, type, rarityFilter, manaValue, sort, scoredOnly] = ids;
  if (ids.some((element) => !element)) {
    console.error("Card Explorer: required filter controls are missing.");
    status.textContent = "Card Explorer controls could not be initialized.";
    return;
  }

  const rarityOrder = { common: 0, uncommon: 1, rare: 2, mythic: 3 };
  const getScores = (card) => scores[card.id] || scores[card.oracle_id] || {};
  const getColors = (card) => card.colors || card.color_identity || [];
  const getImage = (card) =>
    card.image_uris?.normal ||
    card.card_faces?.[0]?.image_uris?.normal ||
    card.image_uris?.small ||
    card.card_faces?.[0]?.image_uris?.small ||
    "";
  const escapeHTML = (value) => String(value ?? "").replace(/[&<>"]/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"
  })[character]);

  function scoreLine(card) {
    const score = getScores(card);
    const predictive = score.predictive || {};
    const observed = score.observed || {};
    const values = [];
    if (predictive.baseline_power) values.push(`Oculus baseline ${predictive.baseline_power.value}/5`);
    if (predictive.role_value) values.push(`Role ${predictive.role_value.value}/5`);
    if (predictive.synergy_potential) values.push(`Synergy ${predictive.synergy_potential.value}/5`);
    if (observed.regularized_gih_score != null) values.push(`17L GIH ${(observed.regularized_gih_score * 100).toFixed(1)}%`);
    if (observed.observed_gih_win_rate != null) values.push(`Raw GIH ${(observed.observed_gih_win_rate * 100).toFixed(1)}%`);
    if (observed.games_in_hand_count != null) values.push(`${observed.games_in_hand_count.toLocaleString()} obs`);
    return values.length ? values.join(" · ") : "Metrics not published yet";
  }

  function render() {
    let filtered = cards.filter((card) => {
      const cardText = `${card.name || ""} ${card.oracle_text || ""} ${(card.card_faces || []).map((face) => face.oracle_text || "").join(" ")}`.toLowerCase();
      const cardColors = getColors(card);
      if (query.value && !cardText.includes(query.value.toLowerCase())) return false;
      if (color.value === "C" && cardColors.length) return false;
      if (color.value === "M" && cardColors.length < 2) return false;
      if (color.value && color.value !== "C" && color.value !== "M" && !cardColors.includes(color.value)) return false;
      if (type.value && !(card.type_line || "").toLowerCase().includes(type.value.toLowerCase())) return false;
      if (rarityFilter.value && card.rarity !== rarityFilter.value) return false;
      if (manaValue.value && (manaValue.value === "5"
        ? Number(card.mana_value) < 5
        : Number(card.mana_value) !== Number(manaValue.value))) return false;
      if (scoredOnly.checked && !Object.keys(getScores(card)).length) return false;
      return true;
    });

    const scoreSortKeys = {
      predictive: "baseline_power",
      role: "role_value",
      synergy: "synergy_potential",
      archetype: "archetype_fit",
      context: "context_sensitivity",
      gih: "regularized_gih_score",
      rawgih: "observed_gih_win_rate",
      sample: "games_in_hand_count"
    };
    filtered.sort((a, b) => {
      if (sort.value === "mv") return Number(a.mana_value || 0) - Number(b.mana_value || 0) || a.name.localeCompare(b.name);
      if (sort.value === "rarity") return (rarityOrder[a.rarity] ?? 9) - (rarityOrder[b.rarity] ?? 9) || a.name.localeCompare(b.name);
      if (scoreSortKeys[sort.value]) {
        const key = scoreSortKeys[sort.value];
        const value = (card) => {
          const score = getScores(card);
          if (["predictive", "role", "synergy", "archetype", "context"].includes(sort.value)) {
            const item = score.predictive?.[key];
            if (sort.value === "archetype" && Array.isArray(item)) {
              return item.reduce((maximum, entry) => Math.max(maximum, Number(entry.value ?? -1)), -1);
            }
            return Number(item?.value ?? -1);
          }
          return Number(score.observed?.[key] ?? -1);
        };
        return value(b) - value(a) || a.name.localeCompare(b.name);
      }
      return a.name.localeCompare(b.name);
    });

    status.textContent = cards.length
      ? `${filtered.length} cards shown · Independent scoring sources; unavailable metrics are not treated as zero.`
      : "Card data is unavailable for this set. The catalog payload was empty or could not be read.";
    grid.innerHTML = filtered.map((card) => {
      const image = getImage(card);
      const cardColors = getColors(card).join("") || "Colorless";
      const faces = card.card_faces || [];
      const oracle = (card.oracle_text || faces[0]?.oracle_text || "").replace(/\n/g, " ").slice(0, 150);
      const hasScores = Object.keys(getScores(card)).length > 0;
      return `<article class="explorer-card">
        <div class="explorer-card-image">${image ? `<img loading="lazy" src="${escapeHTML(image)}" alt="${escapeHTML(card.name)} card">` : ""}</div>
        <div class="explorer-card-body">
          <h2>${escapeHTML(card.name)}</h2>
          <div class="explorer-card-meta">${escapeHTML(card.mana_cost || faces[0]?.mana_cost || "")} · MV ${escapeHTML(card.mana_value ?? "—")} · ${escapeHTML(cardColors)} · ${escapeHTML(card.rarity || "")}</div>
          <p class="explorer-oracle">${escapeHTML(oracle)}</p>
          <p class="explorer-score">${escapeHTML(scoreLine(card))}</p>
          <span class="explorer-score-status">${hasScores ? "Score data available" : "No score artifact"}</span>
        </div>
      </article>`;
    }).join("");
  }

  ids.forEach((element) => {
    element.addEventListener("input", render);
    element.addEventListener("change", render);
  });
  render();
})();