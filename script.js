const navToggle = document.querySelector('.nav-toggle');
const navLinks = document.querySelector('.nav-links');

navToggle?.addEventListener('click', () => {
  const open = navLinks.classList.toggle('open');
  navToggle.setAttribute('aria-expanded', String(open));
});

document.querySelectorAll('.nav-links a').forEach((link) => {
  link.addEventListener('click', () => {
    navLinks.classList.remove('open');
    navToggle?.setAttribute('aria-expanded', 'false');
  });
});

const progress = document.getElementById('reading-progress');
const updateProgress = () => {
  const max = document.documentElement.scrollHeight - window.innerHeight;
  const pct = max > 0 ? (window.scrollY / max) * 100 : 0;
  progress.style.width = `${Math.min(100, pct)}%`;
};
window.addEventListener('scroll', updateProgress, { passive: true });
updateProgress();

const datasetTabs = document.querySelectorAll('.dataset-tab');
const datasetPanels = document.querySelectorAll('.dataset-panel');
datasetTabs.forEach((tab) => {
  tab.addEventListener('click', () => {
    const target = tab.dataset.dataset;
    datasetTabs.forEach((item) => {
      const active = item === tab;
      item.classList.toggle('active', active);
      item.setAttribute('aria-selected', String(active));
    });
    datasetPanels.forEach((panel) => {
      const active = panel.dataset.panel === target;
      panel.hidden = !active;
      panel.classList.toggle('active', active);
    });
  });
});

const comparisonToggles = document.querySelectorAll('.comparison-toggle');
const comparisonCards = document.querySelectorAll('.comparison-card[data-monthly-before]');
comparisonToggles.forEach((toggle) => {
  toggle.addEventListener('click', () => {
    comparisonToggles.forEach((item) => {
      const active = item === toggle;
      item.classList.toggle('active', active);
      item.setAttribute('aria-pressed', String(active));
    });
    const view = toggle.dataset.view;
    comparisonCards.forEach((card) => {
      card.querySelector('.before-value').textContent = card.dataset[`${view}Before`];
      card.querySelector('.after-value').textContent = card.dataset[`${view}After`];
    });
  });
});

const modal = document.getElementById('image-modal');
const modalImage = modal?.querySelector('img');
document.querySelectorAll('[data-modal-image]').forEach((button) => {
  button.addEventListener('click', () => {
    modalImage.src = button.dataset.modalImage;
    modal.showModal();
  });
});
modal?.querySelector('.modal-close')?.addEventListener('click', () => modal.close());
modal?.addEventListener('click', (event) => {
  if (event.target === modal) modal.close();
});
