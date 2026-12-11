(() => {
  const render = report => {
    if (!window.Chart || !report?.metrics) return;
    const old = report.metrics.v0_1, current = report.metrics.v0_2;
    const common = {
      responsive: true,
      maintainAspectRatio: true,
      plugins: { legend: { labels: { color: "#d8e2ef", usePointStyle: true, boxWidth: 8 } } },
      scales: {
        x: { ticks: { color: "#9eadc1" }, grid: { color: "rgba(216,226,239,.08)" } },
        y: { beginAtZero: true, ticks: { color: "#9eadc1" }, grid: { color: "rgba(216,226,239,.1)" } }
      }
    };
    const colors = { old: "rgba(140,235,255,.58)", current: "rgba(196,154,82,.88)" };
    const bar = (id, labels, oldValues, newValues, max) => {
      const canvas = document.getElementById(id);
      if (!canvas) return;
      new Chart(canvas, { type: "bar", data: { labels, datasets: [
        { label: "v0.1.0", data: oldValues, backgroundColor: colors.old, borderRadius: 5 },
        { label: "v0.2.0", data: newValues, backgroundColor: colors.current, borderRadius: 5 }
      ] }, options: { ...common, scales: { ...common.scales, y: { ...common.scales.y, max, ticks: { ...common.scales.y.ticks, callback: value => value + "%" } } } } });
    };
    bar("oculus-agreement-chart", ["Within 5 pp", "Within 10 pp"], [old.within_5_percent, old.within_10_percent], [current.within_5_percent, current.within_10_percent], 30);
    const error = document.getElementById("oculus-error-chart");
    if (error) new Chart(error, { type: "bar", data: { labels: ["Mean absolute rank gap"], datasets: [
      { label: "v0.1.0", data: [old.mean_absolute_rank_gap], backgroundColor: colors.old, borderRadius: 5 },
      { label: "v0.2.0", data: [current.mean_absolute_rank_gap], backgroundColor: colors.current, borderRadius: 5 }
    ] }, options: { ...common, indexAxis: "y", scales: { x: { ...common.scales.y, max: 40, ticks: { ...common.scales.y.ticks, callback: value => value + " pp" } }, y: { ticks: { color: "#9eadc1" }, grid: { display: false } } } } });
    const radar = document.getElementById("oculus-profile-chart");
    if (radar) new Chart(radar, { type: "radar", data: { labels: ["Rank correlation", "Within 5 pp", "Within 10 pp", "Inverse rank error"], datasets: [
      { label: "v0.1.0", data: [old.weighted_mean_set_spearman_estimate, old.within_5_percent, old.within_10_percent, 100-old.mean_absolute_rank_gap], borderColor: "#8cebff", backgroundColor: "rgba(140,235,255,.12)", pointBackgroundColor: "#8cebff" },
      { label: "v0.2.0", data: [current.weighted_mean_set_spearman*100, current.within_5_percent, current.within_10_percent, 100-current.mean_absolute_rank_gap], borderColor: "#c49a52", backgroundColor: "rgba(196,154,82,.16)", pointBackgroundColor: "#e7c98b" }
    ] }, options: { responsive: true, maintainAspectRatio: true, plugins: { legend: { labels: { color: "#d8e2ef", usePointStyle: true } } }, scales: { r: { min: 0, max: 100, ticks: { display: false }, grid: { color: "rgba(216,226,239,.13)" }, angleLines: { color: "rgba(216,226,239,.13)" }, pointLabels: { color: "#d8e2ef", font: { size: 11 } } } } } });
  };
  const load = () => fetch("/data/scoring-history.json").then(response => {
    if (!response.ok) throw new Error("Scoring history could not be loaded");
    return response.json();
  }).then(render).catch(error => console.error(error));
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", load, { once: true });
  else load();
})();
