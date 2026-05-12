(() => {
  const tableBody = document.getElementById('citation-table-body');
  if (!tableBody) return;

  const legitimacyFilters = Array.from(document.querySelectorAll('[data-filter-group="legitimacy"] .filter-btn'));
  const fitFilters = Array.from(document.querySelectorAll('[data-filter-group="fit"] .filter-btn'));
  const searchInput = document.getElementById('citation-search');
  const needsReviewOnly = document.getElementById('needs-review-only');
  const emptyMessage = document.getElementById('citation-empty');
  const rows = Array.from(tableBody.querySelectorAll('tr'));

  let activeLegitimacy = 'all';
  let activeFit = 'all';

  function updateButtons(buttons, activeValue) {
    buttons.forEach((button) => {
      button.classList.toggle('active', button.dataset.value === activeValue);
    });
  }

  function applyFilters() {
    const query = (searchInput?.value || '').trim().toLowerCase();
    const needsReview = Boolean(needsReviewOnly?.checked);
    let visible = 0;

    rows.forEach((row) => {
      const legitimacyMatch = activeLegitimacy === 'all' || row.dataset.legitimacy === activeLegitimacy;
      const fitMatch = activeFit === 'all' || row.dataset.fit === activeFit;
      const reviewMatch = !needsReview || row.dataset.review === 'true';
      const searchMatch = !query || (row.dataset.search || '').includes(query);
      const show = legitimacyMatch && fitMatch && reviewMatch && searchMatch;
      row.hidden = !show;
      if (show) visible += 1;
    });

    if (emptyMessage) {
      emptyMessage.hidden = visible !== 0;
    }
  }

  legitimacyFilters.forEach((button) => {
    button.addEventListener('click', () => {
      activeLegitimacy = button.dataset.value || 'all';
      updateButtons(legitimacyFilters, activeLegitimacy);
      applyFilters();
    });
  });

  fitFilters.forEach((button) => {
    button.addEventListener('click', () => {
      activeFit = button.dataset.value || 'all';
      updateButtons(fitFilters, activeFit);
      applyFilters();
    });
  });

  searchInput?.addEventListener('input', applyFilters);
  needsReviewOnly?.addEventListener('change', applyFilters);

  applyFilters();
})();
