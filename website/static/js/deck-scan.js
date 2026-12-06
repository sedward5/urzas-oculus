(() => {
  "use strict";
  const readJSON = (id, fallback) => {
    const node = document.getElementById(id);
    if (!node?.textContent) return fallback;
    try { return JSON.parse(node.textContent); }
    catch (error) { console.error("Deck Scan: invalid JSON", id, error); return fallback; }
  };
  const cardsPayload = readJSON("deck-scan-data", []);
  const cards = Array.isArray(cardsPayload) ? cardsPayload : [];
  const scores = readJSON("deck-scan-scores", {});
  const config = readJSON("deck-scan-config", {});
  const byId = new Map(cards.filter(card => card.id).map(card => [card.id, card]));
  const byPrinting = new Map();
  const byName = new Map();
  for (const card of cards) {
    const key = (String(card.set || "").toUpperCase() + "|" + String(card.collector_number || "").toUpperCase());
    if (card.set && card.collector_number) byPrinting.set(key, card);
    const name = normalizeName(card.name);
    if (!byName.has(name)) byName.set(name, []);
    byName.get(name).push(card);
  }
  const entry = document.getElementById("deck-scan-entry");
  const results = document.getElementById("deck-scan-results");
  const textarea = document.getElementById("deck-scan-input");
  const inputStatus = document.getElementById("deck-scan-input-status");
  const esc = value => String(value ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
  function normalizeName(value) {
    return String(value || "").normalize("NFKD").replace(/[’‘]/g, "'").replace(/[“”]/g, '"').replace(/\s+/g, " ").trim().toLowerCase();
  }
  const getScore = card => scores?.[card?.id] || {};
  const manaCost = card => card?.mana_cost || card?.card_faces?.[0]?.mana_cost || "";
  const manaValue = card => { const value=card?.mana_value ?? card?.cmc; return value==null || !Number.isFinite(Number(value)) ? null : Math.max(0,Number(value)); };
  const manaSymbols = cost => (String(cost || "").match(/\{[^}]+\}/g) || []).map(symbol => {
    const filename = symbol.slice(1, -1).toUpperCase().replace(/\//g, "");
    return /^[A-Z0-9]+$/.test(filename)
      ? '<img class="mana-symbol explorer-mana-symbol" src="https://svgs.scryfall.io/card-symbols/' + filename + '.svg" alt="' + esc(symbol) + '" title="' + esc(symbol) + '" loading="lazy">'
      : esc(symbol);
  }).join("");
  const image = card => card?.image_uris?.normal || card?.card_faces?.[0]?.image_uris?.normal || card?.image_uris?.small || card?.card_faces?.[0]?.image_uris?.small || "";
  const raritySymbol = card => {
    const rarity = String(card?.rarity || "").toLowerCase();
    const set = String(card?.set || config.setCode || "").toLowerCase();
    if (!/^[a-z0-9]{2,6}$/.test(set)) return '<span class="explorer-rarity-label">' + esc(rarity || "—") + '</span>';
    return '<img class="explorer-rarity-symbol" data-rarity="' + esc(rarity) + '" src="https://svgs.scryfall.io/sets/' + set + '.svg" alt="' + esc(rarity || "rarity") + ' set symbol" title="' + esc(rarity || "rarity") + '" loading="lazy">';
  };
  const rarityOrder = {common:0,uncommon:1,rare:2,mythic:3};
  const predictiveValue = score => {
    const p = score?.predictive || {};
    const values = [p.baselinePower?.value,p.roleValue?.value,p.synergyPotential?.value];
    if (values.some(value => value == null || !Number.isFinite(Number(value)))) return null;
    return Number(values[0]) * .5 + Number(values[1]) * .3 + Number(values[2]) * .2;
  };
  const observedValue = score => {
    const value = score?.observed?.regularizedGIHWinRate;
    return value == null || !Number.isFinite(Number(value)) ? null : Number(value);
  };
  function percentileMap(items) {
    const sorted = items.filter(item => item.value != null).sort((a,b) => a.value-b.value);
    const map = new Map();
    for (let i=0;i<sorted.length;) {
      let end=i;
      while(end+1<sorted.length && sorted[end+1].value===sorted[i].value) end++;
      const rank=sorted.length===1?100:((i+end)/2)/(sorted.length-1)*100;
      for(let j=i;j<=end;j++) map.set(sorted[j].id,rank);
      i=end+1;
    }
    return map;
  }
  const oculusRanks = percentileMap(cards.map(card=>({id:card.id,value:predictiveValue(getScore(card))})));
  const landsRanks = percentileMap(cards.map(card=>({id:card.id,value:observedValue(getScore(card))})));
  const grade = rank => rank==null?"—":rank>=97?"A+":rank>=90?"A":rank>=80?"A−":rank>=70?"B+":rank>=60?"B":rank>=50?"B−":rank>=40?"C+":rank>=30?"C":rank>=20?"C−":"D";
  const pct = value => value==null?"—":(Number(value)*100).toFixed(1)+"%";
  const cardMetric = card => {
    if (!card) return '<span class="deck-scan-missing">No card data in this draft environment</span>';
    const score=getScore(card);
    const pg=grade(oculusRanks.get(card.id)), lg=grade(landsRanks.get(card.id));
    const oculusIcon='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.5 14.2 9.8 20.5 12l-6.3 2.2L12 20.5l-2.2-6.3L3.5 12l6.3-2.2L12 3.5Z M19 2l.8 2.2L22 5l-2.2.8L19 8l-.8-2.2L16 5l2.2-.8L19 2Z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    const landsIcon='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19.5h16M5 17V5m1 10 4-4 3 2 5-6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="18" cy="7" r="1.5" fill="currentColor"/></svg>';
    return '<div class="deck-scan-metrics">'+
      '<div class="deck-scan-metric"><span class="deck-scan-metric-icon score-source-icon" aria-label="Oculus Pick Index">'+oculusIcon+'<span class="metric-tooltip" role="tooltip"><strong>Oculus Pick Index</strong>Experimental blend of baseline power (50%), role value (30%), and synergy potential (20%). A+ through D are percentile bands relative to this draft environment.</span></span><strong>'+pg+'</strong></div>'+
      '<div class="deck-scan-metric observed"><span class="deck-scan-metric-icon score-source-icon" aria-label="17Lands Pick Index">'+landsIcon+'<span class="metric-tooltip" role="tooltip"><strong>17Lands Pick Index</strong>Relative rank by regularized games-in-hand win rate in the published dataset. Historical outcomes, not a draft-context recommendation.</span></span><strong>'+lg+'</strong></div>'+
      '</div>';
  };
  function parseExport(text) {
    const decks={main:[],side:[]};
    let section="main", parsed=0, ignored=[];
    for(const raw of String(text||"").split(/\r?\n/)) {
      const line=raw.trim();
      if(!line) continue;
      if(/^deck$/i.test(line)){section="main";continue;}
      if(/^sideboard$/i.test(line)){section="side";continue;}
      if(/^(companion|commander|maybe)$/i.test(line)) continue;
      const match=line.match(/^(\d+)\s+(.+?)\s+\(([A-Za-z0-9]+)\)\s+([A-Za-z0-9*_-]+)(?:\s+.*)?$/);
      if(!match){ignored.push(line);continue;}
      const quantity=Math.max(1,Math.min(99,Number(match[1])||1));
      const name=match[2].trim(), set=match[3].toUpperCase(), collector=match[4].replace(/^\*/,"");
      let card=byPrinting.get(set+"|"+collector.toUpperCase())||null;
      if(card && normalizeName(card.name)!==normalizeName(name)) card=null;
      if(!card) {
        const candidates=byName.get(normalizeName(name))||[];
        if(candidates.length===1 || (candidates.length>1 && candidates.every(candidate=>candidate.oracle_id===candidates[0].oracle_id))) card=candidates[0];
      }
      const existing=decks[section].find(item=>(card&&item.card?.id===card.id)||(!card&&!item.card&&item.name===name&&item.set===set&&item.collector===collector));
      if(existing) existing.quantity+=quantity;
      else decks[section].push({card,name,set,collector,quantity});
      parsed++;
    }
    return {decks,parsed,ignored};
  }
  const encodeUnknown = item => {
    const bytes = new TextEncoder().encode(JSON.stringify({name:item.name,set:item.set,collector:item.collector,quantity:item.quantity}));
    let binary = "";
    for (const byte of bytes) binary += String.fromCharCode(byte);
    return btoa(binary).replace(/\\+/g,"-").replace(/\\//g,"_").replace(/=+$/g,"");
  };
  const decodeUnknown = value => {
    const binary = atob(value.replace(/-/g,"+").replace(/_/g,"/") + "=".repeat((4-value.length%4)%4));
    const bytes = Uint8Array.from(binary, character => character.charCodeAt(0));
    return JSON.parse(new TextDecoder().decode(bytes));
  };
  function encodeItems(items) {
    return items.map(item => item.card
      ? item.card.id+"~"+item.quantity
      : "x~"+encodeUnknown(item)
    ).join(",");
  }
  function decodeItems(value) {
    if(!value)return [];
    return value.split(",").map(token=>{
      const parts=token.split("~");
      if(parts[0]==="x"&&parts[1]) {
        try { const item=decodeUnknown(parts[1]); return {card:null,...item}; } catch(error) { return null; }
      }
      const card=byId.get(parts[0]);
      return card?{card,name:card.name,set:String(card.set||"").toUpperCase(),collector:String(card.collector_number||""),quantity:Math.max(1,Number(parts[1])||1)}:null;
    }).filter(Boolean);
  }
  function permalink(decks) {
    const url=new URL(window.location.href);
    url.search="";
    const main=encodeItems(decks.main), side=encodeItems(decks.side);
    if(main)url.searchParams.set("d",main);
    if(side)url.searchParams.set("s",side);
    return url.toString();
  }
  function cardTile(item) {
    const card=item.card;
    const name=card?.name||item.name;
    const img=image(card);
    const title=card && img
      ? '<details class="card-preview"><summary>'+esc(name)+'</summary><span class="card-preview-image"><img src="'+esc(img)+'" alt="'+esc(name)+'" loading="lazy" decoding="async"></span></details>'
      : '<span class="deck-scan-card-name">'+esc(name)+'</span>';
    const meta=card
      ? '<div class="deck-scan-card-cost"><span class="explorer-mana-cost">'+(manaSymbols(manaCost(card))||'<span class="explorer-no-cost">—</span>')+'</span><span class="explorer-card-rarity">'+raritySymbol(card)+'</span></div>'
      : '<div class="deck-scan-card-cost"><span class="deck-scan-printing">'+esc(item.set)+' · '+esc(item.collector)+'</span></div>';
    return '<article class="deck-scan-card"><div class="deck-scan-card-heading"><strong>'+title+'</strong>'+(item.quantity>1?'<span class="deck-scan-quantity">'+item.quantity+'x</span>':'')+'</div>'+meta+'<div class="deck-scan-card-body">'+cardMetric(card)+'</div></article>';
  }
  function renderColumns(target,items) {
    if(!items.length){target.innerHTML='<p class="deck-scan-empty">No cards in this section.</p>';return;}
    const groups=new Map();
    for(const item of items) {
      const mv=manaValue(item.card);
      const key=!item.card?"?":String(mv==null?"?":mv);
      const groupKey=item.card && /\bLand\b/i.test(String(item.card.type_line||""))?"lands":key;
      if(!groups.has(groupKey))groups.set(groupKey,[]);
      groups.get(groupKey).push(item);
    }
    const numericKeys=[...groups.keys()].filter(key=>key!=="?"&&key!=="lands").sort((a,b)=>Number(a)-Number(b));
    const keys=[...numericKeys,...(groups.has("?")?["?"]:[]),...(groups.has("lands")?["lands"]:[])];
    target.innerHTML=keys.map(key=>{
      const label=key==="?"?"Unmatched":key==="lands"?"Lands":key;
      const sorted=groups.get(key).sort((a,b)=>String(a.card?.name||a.name).localeCompare(String(b.card?.name||b.name)));
      return '<section class="deck-scan-mv-column'+(key==="lands"?' deck-scan-lands-column':'')+'"><h3>'+esc(label)+'</h3><div class="deck-scan-mv-cards">'+sorted.map(cardTile).join("")+'</div></section>';
    }).join("");
  }
  function showDeck(decks,updateURL=true) {
    const main=decks.main||[], side=decks.side||[];
    renderColumns(document.getElementById("deck-scan-main"),main);
    renderColumns(document.getElementById("deck-scan-sideboard"),side);
    const total=items=>items.reduce((sum,item)=>sum+item.quantity,0);
    document.getElementById("deck-scan-main-count").textContent=main.length+" unique cards · "+total(main)+" total";
    document.getElementById("deck-scan-side-count").textContent=side.length+" unique cards · "+total(side)+" total";
    entry.hidden=true;results.hidden=false;
    if(updateURL) {
      const url=permalink(decks);
      window.history.pushState({deckScan:true},"",url);
    }
    const unmatched=[...main,...side].filter(item=>!item.card);
    const warning=document.getElementById("deck-scan-unmatched");
    warning.hidden=!unmatched.length;
    warning.textContent=unmatched.length+" card line(s) are outside the published card catalog. They are preserved in this permalink but have no card metrics in this environment.";
  }
  document.getElementById("deck-scan-submit").addEventListener("click",()=>{
    const parsed=parseExport(textarea.value);
    if(!parsed.parsed){inputStatus.textContent="No Arena card lines found. Paste the Deck / Sideboard export and try again.";return;}
    if(parsed.ignored.length) inputStatus.textContent=parsed.parsed+" card lines read; "+parsed.ignored.length+" non-card line(s) ignored.";
    else inputStatus.textContent=parsed.parsed+" card lines read.";
    showDeck(parsed.decks,true);
  });
  document.getElementById("deck-scan-copy").addEventListener("click",async()=>{
    const url=window.location.href;
    const status=document.getElementById("deck-scan-link-status");
    try{await navigator.clipboard.writeText(url);status.textContent="Permalink copied.";}
    catch(error){status.textContent=url;}
  });
  document.getElementById("deck-scan-edit").addEventListener("click",()=>{
    entry.hidden=false;results.hidden=true;textarea.focus();
  });
  window.addEventListener("popstate",()=>{
    const params=new URLSearchParams(window.location.search);
    if(params.has("d")||params.has("s"))showDeck({main:decodeItems(params.get("d")),side:decodeItems(params.get("s"))},false);
    else{entry.hidden=false;results.hidden=true;}
  });
  const params=new URLSearchParams(window.location.search);
  if(params.has("d")||params.has("s")) showDeck({main:decodeItems(params.get("d")),side:decodeItems(params.get("s"))},false);
})();
