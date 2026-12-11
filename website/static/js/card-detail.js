(() => {
  const dialog = document.getElementById("card-detail-dialog");
  const content = document.getElementById("card-detail-content");
  const title = document.getElementById("card-detail-title");
  if (!dialog || !content || !title) return;

  const payloadCache = new Map();
  let lookupPromise = null;
  let activeTrigger = null;
  const esc = value => String(value ?? "").replace(/[&<>"']/g, char => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  }[char]));
  const number = value => value == null || !Number.isFinite(Number(value)) ? "—" : Number(value).toLocaleString(undefined, {maximumFractionDigits: 3});
  const percent = value => value == null || !Number.isFinite(Number(value)) ? "—" : (Number(value) * 100).toFixed(1) + "%";
  const humanize = value => String(value || "").replace(/([a-z])([A-Z])/g, "$1 $2").replace(/[._-]+/g, " ").replace(/\b\w/g, letter => letter.toUpperCase());

  async function fetchJson(path, label) {
    let response;
    try {
      response = await fetch(new URL(path, window.location.origin).href, { credentials: "same-origin" });
    } catch (error) {
      throw new Error("Could not request " + label + ". Check the preview URL and network connection. " + (error?.message || ""));
    }
    if (!response.ok) {
      if (response.status === 404) throw new Error(label + " was not found (HTTP 404). The card-detail data may not have been generated or published by the site build.");
      throw new Error(label + " could not be loaded (HTTP " + response.status + ").");
    }
    try { return await response.json(); }
    catch (error) { throw new Error(label + " returned invalid JSON. Rebuild and republish the card-detail data."); }
  }

  async function getLookup() {
    if (!lookupPromise) lookupPromise = fetchJson("/data/card-details/index.json", "Card lookup index").catch(error => { lookupPromise = null; throw error; });
    return lookupPromise;
  }

  async function getSet(setCode) {
    const code = String(setCode || "").trim().toUpperCase();
    if (!/^[A-Z0-9]{2,6}$/.test(code)) throw new Error("Invalid set code “" + code + "”. Set codes must contain 2–6 letters or numbers.");
    if (!payloadCache.has(code)) payloadCache.set(code, fetchJson("/data/card-details/" + encodeURIComponent(code.toLowerCase()) + ".json", "Card data for " + code).catch(error => { payloadCache.delete(code); throw error; }));
    return payloadCache.get(code);
  }

  function section(titleText, inner, className = "") {
    return `<section class="card-hud-section ${className}"><h3>${esc(titleText)}</h3>${inner}</section>`;
  }

  function predictivePanel(score, models, grades) {
    const p = score?.predictive;
    if (!p) return section("Oculus Pick Index", '<p class="card-hud-muted">No predictive score is available for this printing.</p>');
    const dimensions = [
      ["Baseline power", p.baselinePower],
      ["Role value", p.roleValue],
      ["Synergy potential", p.synergyPotential],
      ["Context sensitivity", p.contextSensitivity]
    ];
    const rows = dimensions.filter(([, item]) => item).map(([label, item]) =>
      `<div class="card-hud-metric"><dt>${label}</dt><dd>${number(item.value)} / 5 <small>${esc(item.confidence || "confidence unavailable")}</small></dd><p>${esc(item.rationale || "")}</p>${item.featureIDs?.length ? `<span class="card-hud-features">Signals: ${item.featureIDs.map(esc).join(" · ")}</span>` : ""}</div>`
    ).join("");
    const roles = p.roles?.length ? `<p class="card-hud-muted">Detected structural roles: ${p.roles.map(role => esc(humanize(role))).join(", ")}</p>` : "";
    const fits = p.archetypeFits?.length ? `<ul class="card-hud-list">${p.archetypeFits.map(fit => `<li><strong>${esc(fit.archetypeID)}</strong> · ${number(fit.value)} / 5 · ${esc(fit.confidence || "")}<small>${esc(fit.evidence || "")}</small></li>`).join("")}</ul>` : "";
    const limitations = p.limitations?.length ? `<details class="card-hud-disclosure"><summary>Model limitations</summary><ul class="card-hud-list">${p.limitations.map(item => `<li>${esc(item)}</li>`).join("")}</ul></details>` : "";
    return section("Oculus Pick Index", `<div class="card-hud-grade"><strong>${esc(grades.oculus || "—")}</strong><span>Pick Index grade</span><small>Index ${number(grades.oculusIndex)} · ${grades.oculusPercentile == null ? "—" : number(grades.oculusPercentile) + "th percentile"}</small></div><p class="card-hud-muted">Model ${esc(p.modelVersion || models?.predictive?.modelVersion || "version unavailable")}${models?.predictive?.cutoff ? " · cutoff " + esc(models.predictive.cutoff) : ""}</p><dl class="card-hud-metrics">${rows}</dl>${roles}${fits}${limitations}`);
  }

  function observedPanel(score, models, grades) {
    const o = score?.observed;
    if (!o || !Object.keys(o).length) return section("17Lands Pick Index", '<p class="card-hud-muted">No 17Lands observation is available for this card in this draft environment.</p>');
    const metricLabels = {
      regularizedGIHWinRate: "Regularized GIH win rate", rawGIHWinRate: "Raw GIH win rate",
      drawnWinRate: "Drawn win rate", openingHandWinRate: "Opening hand win rate",
      gamesPlayedWinRate: "Games played win rate", gamesNotSeenWinRate: "Games not seen win rate",
      improvementInHand: "Improvement in hand", playRate: "Play rate",
      averageTakenAt: "Average taken at", averageLastSeen: "Average last seen",
      pickCount: "Draft picks", gamesInHandCount: "Games in hand", drawnCount: "Drawn count",
      openingHandCount: "Opening hand count", gamesPlayedCount: "Games played",
      gamesNotSeenCount: "Games not seen", seenCount: "Seen count"
    };
    const rows = Object.entries(o).filter(([key, value]) => key !== "cardName" && key !== "scryfallID" && value != null).map(([key, value]) => {
      const isRate = /WinRate$|playRate$|improvementInHand$/.test(key);
      const display = isRate ? percent(value) : number(value);
      return `<div class="card-hud-observed-metric"><dt>${esc(metricLabels[key] || humanize(key))}</dt><dd>${esc(display)}</dd></div>`;
    }).join("");
    const scope = models?.observed?.scope || {};
    const provenance = [scope.eventType, scope.userGroup, models?.observed?.snapshotID ? "Snapshot " + models.observed.snapshotID : ""].filter(Boolean).join(" · ");
    return section("17Lands Pick Index", `<div class="card-hud-grade"><strong>${esc(grades.lands || "—")}</strong><span>Pick Index grade</span><small>Index ${number(grades.landsIndex)} · ${grades.landsPercentile == null ? "—" : number(grades.landsPercentile) + "th percentile"}</small></div><p class="card-hud-muted">${esc(provenance || "Published event scope unavailable")}</p><dl class="card-hud-observed-grid">${rows}</dl>`);
  }

  function detectionPanel(matches) {
    const impactFor = item => {
      const base = Number(item.scoreDelta) > 0
        ? "Archetype score " + item.scoreBefore + " → " + item.scoreAfter + " (+" + item.scoreDelta + ")"
        : item.impact || "Detected; no scoring impact recorded";
      return item.modelImpact ? base + " · " + item.modelImpact : base;
    };
    if (!matches?.length) return section("Detection evidence", '<p class="card-hud-muted">No scoring-model, archetype, role, or downside detections match this card in this format.</p>');
    const groups = [
      ["Archetype and synergy", matches.filter(item => item.category === "archetype" || (item.category === "predictive" && item.type === "synergy"))],
      ["Cost and context notes", matches.filter(item => item.category === "annotation")],
      ["Functional roles", matches.filter(item => item.type?.startsWith("role."))],
      ["Downside", matches.filter(item => item.type === "downside")]
    ];
    const html = groups.filter(([, items]) => items.length).map(([label, items]) => `<div class="card-hud-detection-group"><h4>${label}</h4>${items.map(item => `<article class="card-hud-detection"><div class="card-hud-detection-heading"><strong>${esc(item.name || item.id)}</strong><span class="card-hud-tag">${esc(item.role ? humanize(item.role) : item.label || humanize(item.type))}</span></div>${item.archetype ? `<p class="card-hud-muted">${esc(item.archetype)}</p>` : ""}${item.points ? `<p class="card-hud-impact">Configured signal: +${number(item.points)} point(s)</p>` : ""}<p class="card-hud-impact">${esc(impactFor(item))}</p>${item.rationale ? `<p class="card-hud-muted">${esc(item.rationale)}</p>` : ""}</article>`).join("")}</div>`).join("");
    return section("Detection evidence", html);
  }

  function renderCard(card, payload, trigger) {
    const score = card.score || {};
    const grades = card.grades || score.grades || {};
    const fallbackImage = trigger.querySelector("img")?.src || "";
    const image = card.image || fallbackImage;
    title.textContent = card.name || trigger.dataset.cardName || "Card detail";
    const hasFaces = card.faces?.length > 1;
    const faceText = hasFaces ? card.faces.map(face => `<div class="card-hud-face"><strong>${esc(face.name)}</strong>${face.typeLine ? `<span>${esc(face.typeLine)}</span>` : ""}<p>${esc(face.oracleText || "")}</p></div>`).join("") : "";
    const cardText = hasFaces ? "" : card.oracleText ? `<p class="card-hud-oracle">${esc(card.oracleText)}</p>` : '<p class="card-hud-muted">Oracle text is not available in the published card catalog.</p>';
    const metadata = [card.manaCost, card.typeLine, card.power != null && card.toughness != null ? card.power + "/" + card.toughness : "", card.rarity ? humanize(card.rarity) : "", card.setName || card.set].filter(Boolean);
    content.innerHTML = `
      <div class="card-hud-overview">
        <div class="card-hud-art">${image ? `<img src="${esc(image)}" alt="${esc(card.name)} card image">` : '<div class="card-hud-no-art">Card image unavailable</div>'}</div>
        <div class="card-hud-identity"><p class="card-hud-meta">${metadata.map(esc).join(" · ")}</p>${cardText}${faceText}${card.scryfallURI ? `<a class="card-hud-external" href="${esc(card.scryfallURI)}" target="_blank" rel="noopener noreferrer">Open on Scryfall ↗</a>` : ""}</div>
      </div>
      <div class="card-hud-score-grid">
        ${predictivePanel(score, payload.models, grades)}
        ${observedPanel(score, payload.models, grades)}
      </div>
      ${detectionPanel(card.matches || [])}
    `;
  }

  function showLoadError(error, trigger, suggestSet) {
    const name = trigger.dataset.cardName || "Card";
    const image = trigger.querySelector("img")?.src || "";
    const hint = suggestSet ? '<p class="card-hud-muted">If this card belongs to a specific draft format, add <code>set="ABC"</code> to the shortcode.</p>' : "";
    content.innerHTML = '<div class="card-hud-overview">' + (image ? '<div class="card-hud-art"><img src="' + esc(image) + '" alt="' + esc(name) + ' card image"></div>' : "") + '<div><h3>' + esc(name) + '</h3><p class="card-hud-muted">' + esc(error.message || "Detailed card data is unavailable.") + '</p>' + hint + '</div></div>';
  }

  async function openRecord(record, trigger) {
    content.innerHTML = '<p class="card-detail-loading">Loading card analysis…</p>';
    try {
      const payload = await getSet(record.set);
      const card = payload.cards?.[record.id] || Object.values(payload.cards || {}).find(item => item.name?.toLocaleLowerCase() === String(trigger.dataset.cardName).toLocaleLowerCase());
      if (!card) throw new Error("Card details are not present in the published format index.");
      renderCard(card, payload, trigger);
    } catch (error) {
      showLoadError(error, trigger, false);
    }
  }

  async function handleTrigger(trigger) {
    activeTrigger = trigger;
    title.textContent = trigger.dataset.cardName || "Card detail";
    if (!dialog.open) dialog.showModal();
    const name = String(trigger.dataset.cardName || "").toLocaleLowerCase().trim().replace(/\s+/g, " ");
    const set = String(trigger.dataset.cardSet || "").toUpperCase();
    const id = trigger.dataset.cardId || "";
    if (set) return openRecord({set, id}, trigger);
    try {
      content.innerHTML = '<p class="card-detail-loading">Finding card data…</p>';
      const index = await getLookup();
      const candidates = index.cards?.[name] || [];
      if (!candidates.length) throw new Error("This card is not in an acquired draft-format catalog.");
      if (candidates.length === 1) return openRecord(candidates[0], trigger);
      content.innerHTML = `<div class="card-hud-choice"><p>This card appears in more than one draft format. Choose the format whose scores and detections you want to inspect.</p>${candidates.map(item => `<button type="button" class="card-hud-choice-button" data-set-choice="${esc(item.set)}" data-card-choice-id="${esc(item.id)}"><strong>${esc(item.set)}</strong><span>${esc(item.setName)}</span></button>`).join("")}</div>`;
    } catch (error) {
      showLoadError(error, trigger, true);
    }
  }

  document.addEventListener("click", event => {
    const trigger = event.target.closest(".card-detail-trigger");
    if (trigger) {
      event.preventDefault();
      handleTrigger(trigger);
      return;
    }
    const choice = event.target.closest("[data-set-choice]");
    if (choice && activeTrigger) {
      openRecord({set: choice.dataset.setChoice, id: choice.dataset.cardChoiceId}, activeTrigger);
      return;
    }
    if (event.target.closest("[data-card-detail-close]")) dialog.close();
  });
  dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener("close", () => {
    activeTrigger?.focus();
    activeTrigger = null;
  });
})();
