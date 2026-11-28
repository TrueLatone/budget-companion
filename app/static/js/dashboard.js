(() => {
  "use strict";
  const dashboard = document.querySelector(".db-dashboard");
  if (!dashboard) return;

  let openBar = null;
  function closeDetails() {
    if (openBar) openBar.setAttribute("aria-expanded", "false");
    openBar = null;
  }

  document.addEventListener("click", (event) => {
    const bar = event.target.closest("[data-month-details]");
    const wasOpen = bar && bar === openBar;
    closeDetails();
    if (bar && !wasOpen) {
      bar.setAttribute("aria-expanded", "true");
      openBar = bar;
    }
  });

  dashboard.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeDetails();
  });

  const historyNav = dashboard.querySelector("[data-history-url]");

  function historyUrl(href, offset) {
    const url = new URL(href, window.location.href);
    if (offset > 0) url.searchParams.set("history_offset", String(offset));
    else url.searchParams.delete("history_offset");
    return url.href;
  }

  function syncBalanceControls(offset, maximum, range) {
    if (!historyNav) return;
    const step = Number(historyNav.dataset.historyStep);
    const links = [
      [historyNav.querySelector("[data-history-older]"), Math.min(maximum, offset + step)],
      [historyNav.querySelector("[data-history-newer]"), Math.max(0, offset - step)],
    ];
    for (const [link, target] of links) {
      if (target === offset) {
        link.removeAttribute("href");
        link.setAttribute("aria-disabled", "true");
      } else {
        link.href = historyUrl(historyNav.dataset.historyUrl, target);
        link.removeAttribute("aria-disabled");
      }
    }
    historyNav.querySelector(".db-history-range").textContent = range;
  }

  dashboard.querySelectorAll("[data-chart-url]").forEach((scrollbar) => {
    const plot = document.getElementById(scrollbar.getAttribute("aria-controls"));
    if (!plot) return;
    let displayed = scrollbar.value;
    let timer;
    let pending;
    scrollbar.hidden = false;

    scrollbar.addEventListener("input", () => {
      window.clearTimeout(timer);
      pending?.abort();
      pending = null;
      const position = scrollbar.value;
      if (position === displayed) {
        plot.removeAttribute("aria-busy");
        return;
      }

      plot.setAttribute("aria-busy", "true");
      timer = window.setTimeout(async () => {
        const request = new AbortController();
        pending = request;
        const maximum = Number(scrollbar.max);
        const offset = maximum - Number(position);
        const url = new URL(scrollbar.dataset.chartUrl, window.location.href);
        url.searchParams.set("offset", String(offset));
        try {
          const response = await window.fetch(url, { signal: request.signal, cache: "no-store" });
          if (!response.ok || response.redirected) throw new Error("Could not load chart");

          const fragment = document.createElement("template");
          fragment.innerHTML = await response.text();
          const chart = fragment.content.firstElementChild;
          if (!chart?.matches(".db-month-chart[data-chart-range]")) throw new Error("Invalid chart");
          if (request.signal.aborted) return;

          closeDetails();
          plot.replaceChildren(chart);
          scrollbar.setAttribute("aria-valuetext", chart.dataset.chartRange);
          if (plot.hasAttribute("data-balance-swipe")) syncBalanceControls(offset, maximum, chart.dataset.chartRange);
          displayed = position;
        } catch {
          if (!request.signal.aborted) scrollbar.value = displayed;
        } finally {
          if (pending === request) {
            pending = null;
            plot.removeAttribute("aria-busy");
          }
        }
      }, 90);
    });
  });

  const swipeZone = dashboard.querySelector("[data-balance-swipe]");
  if (!swipeZone) return;
  let start = null;
  swipeZone.addEventListener("pointerdown", (event) => {
    if (event.pointerType !== "touch" || !event.isPrimary) return;
    start = { x: event.clientX, y: event.clientY };
  });
  swipeZone.addEventListener("pointercancel", () => { start = null; });
  swipeZone.addEventListener("pointerup", (event) => {
    if (!start || event.pointerType !== "touch" || !event.isPrimary) return;
    const horizontal = event.clientX - start.x;
    const vertical = event.clientY - start.y;
    start = null;
    if (Math.abs(horizontal) < 48 || Math.abs(horizontal) < Math.abs(vertical) * 1.5) return;

    const direction = horizontal > 0 ? "older" : "newer";
    const link = dashboard.querySelector("[data-history-" + direction + "]");
    if (link?.href) window.location.assign(link.href);
  });
})();
