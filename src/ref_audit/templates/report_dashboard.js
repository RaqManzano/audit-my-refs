(() => {
  function updateButtonState(buttons, activeValue) {
    buttons.forEach((button) => {
      button.classList.toggle("active", button.dataset.value === activeValue);
    });
  }

  function collapseDetailRow(row) {
    const detailId = row.querySelector(".row-toggle")?.getAttribute("aria-controls");
    if (!detailId) return;
    const detailRow = document.getElementById(detailId);
    if (!detailRow) return;
    detailRow.hidden = true;
    const toggle = row.querySelector(".row-toggle");
    if (toggle) {
      toggle.setAttribute("aria-expanded", "false");
      toggle.textContent = "View details";
    }
  }

  function setupFilters() {
    const table = document.getElementById("citation-review-table");
    if (!table) return;

    const rows = Array.from(table.querySelectorAll("tbody tr.citation-row"));
    const legitimacyButtons = Array.from(document.querySelectorAll('[data-filter-group="legitimacy"] .filter-btn'));
    const fitButtons = Array.from(document.querySelectorAll('[data-filter-group="fit"] .filter-btn'));
    const searchInput = document.getElementById("citation-search");
    const reviewOnly = document.getElementById("needs-review-only");
    const emptyMessage = document.getElementById("citation-empty");

    let activeLegitimacy = "all";
    let activeFit = "all";

    function applyFilters() {
      const query = (searchInput?.value || "").trim().toLowerCase();
      const reviewChecked = Boolean(reviewOnly?.checked);
      let visibleCount = 0;

      rows.forEach((row) => {
        const legitimacyMatch = activeLegitimacy === "all" || row.dataset.legitimacy === activeLegitimacy;
        const fitMatch = activeFit === "all" || row.dataset.fit === activeFit;
        const reviewMatch = !reviewChecked || row.dataset.review === "review";
        const searchMatch = !query || (row.dataset.search || "").includes(query);
        const show = legitimacyMatch && fitMatch && reviewMatch && searchMatch;
        row.hidden = !show;
        const detailId = row.querySelector(".row-toggle")?.getAttribute("aria-controls");
        const detailRow = detailId ? document.getElementById(detailId) : null;
        if (!show && detailRow) {
          detailRow.hidden = true;
          collapseDetailRow(row);
        } else if (show) {
          visibleCount += 1;
        }
      });

      if (emptyMessage) {
        emptyMessage.hidden = visibleCount !== 0;
      }
    }

    legitimacyButtons.forEach((button) => {
      button.addEventListener("click", () => {
        activeLegitimacy = button.dataset.value || "all";
        updateButtonState(legitimacyButtons, activeLegitimacy);
        applyFilters();
      });
    });

    fitButtons.forEach((button) => {
      button.addEventListener("click", () => {
        activeFit = button.dataset.value || "all";
        updateButtonState(fitButtons, activeFit);
        applyFilters();
      });
    });

    searchInput?.addEventListener("input", applyFilters);
    reviewOnly?.addEventListener("change", applyFilters);

    table.querySelectorAll(".row-toggle").forEach((toggle) => {
      toggle.addEventListener("click", () => {
        const detailId = toggle.getAttribute("aria-controls");
        if (!detailId) return;
        const detailRow = document.getElementById(detailId);
        if (!detailRow) return;
        const expanded = toggle.getAttribute("aria-expanded") === "true";
        detailRow.hidden = expanded;
        toggle.setAttribute("aria-expanded", expanded ? "false" : "true");
        toggle.textContent = expanded ? "View details" : "Hide details";
      });
    });

    applyFilters();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setupFilters);
  } else {
    setupFilters();
  }
})();
