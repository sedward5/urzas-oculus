(() => {
  const ready = () => {
    if (!window.Chart) return;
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
      new Chart(canvas, {
        type: "bar",
        data: { labels, datasets: [
          { label: "v0.1.0", data: oldValues, backgroundColor: colors.old, borderRadius: 5 },
          { label: "v0.2.0", data: newValues, backgroundColor: colors.current, borderRadius: 5 }
        ] },
        options: { ...common, scales: { ...common.scales, y: { ...common.scales.y, max, ticks: { ...common.scales.y.ticks, callback: value => value + "%" } } } }
      });
    };
    bar("oculus-agreement-chart", ["Within 5 pp", "Within 10 pp"], [12.64, 22.17], [12.56, 23.56], 30);
    const error = document.getElementById("oculus-error-chart");
    if (error) new Chart(error, {
      type: "bar",
      data: { labels: ["Mean absolute rank gap"], datasets: [
        { label: "v0.1.0", data: [30.90], backgroundColor: colors.old, borderRadius: 5 },
        { label: "v0.2.0", data: [29.77], backgroundColor: colors.current, borderRadius: 5 }
      ] },
      options: { ...common, indexAxis: "y", scales: { x: { ...common.scales.y, max: 40, ticks: { ...common.scales.y.ticks, callback: value => value + " pp" } }, y: { ticks: { color: "#9eadc1" }, grid: { display: false } } } }
    });
    const radar = document.getElementById("oculus-profile-chart");
    if (radar) new Chart(radar, {
      type: "radar",
      data: { labels: ["Rank correlation", "Within 5 pp", "Within 10 pp", "Inverse rank error"], datasets: [
        { label: "v0.1.0", data: [10.1, 12.64, 22.17, 69.1], borderColor: "#8cebff", backgroundColor: "rgba(140,235,255,.12)", pointBackgroundColor: "#8cebff" },
        { label: "v0.2.0", data: [16.48, 12.56, 23.56, 70.23], borderColor: "#c49a52", backgroundColor: "rgba(196,154,82,.16)", pointBackgroundColor: "#e7c98b" }
      ] },
      options: { responsive: true, maintainAspectRatio: true, plugins: { legend: { labels: { color: "#d8e2ef", usePointStyle: true } } }, scales: { r: { min: 0, max: 100, ticks: { display: false }, grid: { color: "rgba(216,226,239,.13)" }, angleLines: { color: "rgba(216,226,239,.13)" }, pointLabels: { color: "#d8e2ef", font: { size: 11 } } } } }
    });
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ready, { once: true });
  else ready();
})();
