(() => {
  'use strict';
  const home = document.querySelector('.bellman-home');
  if (!home) return;

  const modelTabs = [...home.querySelectorAll('[data-model]')];
  const modelFrame = home.querySelector('#home-model-frame');
  // The frame's scripts weigh more than the page; they load when the Applications section arrives.
  function loadFrame() {
    if (!modelFrame.getAttribute('src') && modelFrame.dataset.src) modelFrame.src = modelFrame.dataset.src;
  }
  if ('IntersectionObserver' in window) {
    new IntersectionObserver((entries, observer) => {
      if (entries.some(entry => entry.isIntersecting)) { loadFrame(); observer.disconnect(); }
    }, {rootMargin: '240px 0px'}).observe(home.querySelector('#home-model-panel'));
  } else loadFrame();
  function selectModel(tab, focus = false) {
    if (tab.getAttribute('aria-selected') !== 'true') {
      const model = tab.dataset.model;
      const loaded = Boolean(modelFrame.getAttribute('src'));
      const url = new URL(loaded ? modelFrame.src : modelFrame.dataset.src, location.href);
      url.searchParams.set('model', model);
      if (loaded) modelFrame.contentWindow.location.replace(url.href);
      else modelFrame.dataset.src = url.href;
      history.replaceState({...history.state, bellmanModel: model}, '');
      modelFrame.title = tab.textContent + ' model: interactive diagram and source';
      home.querySelector('#home-model-panel').setAttribute('aria-labelledby', tab.id);
      modelTabs.forEach(item => {
        const active = item === tab;
        item.setAttribute('aria-selected', String(active));
        item.tabIndex = active ? 0 : -1;
      });
    }
    if (focus) tab.focus();
  }
  modelTabs.forEach(tab => {
    tab.addEventListener('click', () => selectModel(tab));
    tab.addEventListener('keydown', event => {
      // The tabs are a row on a wide window and a column on a narrow one, so both pairs of arrow keys move between them.
      const step = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[event.key];
      if (!step && !['Home', 'End'].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === 'Home' ? 0 : event.key === 'End' ? modelTabs.length - 1
        : (modelTabs.indexOf(tab) + step + modelTabs.length) % modelTabs.length;
      selectModel(modelTabs[next], true);
    });
  });

  function restoreModel() {
    const saved = modelTabs.find(tab => tab.dataset.model === history.state?.bellmanModel);
    if (saved) selectModel(saved);
  }
  restoreModel();
  addEventListener('pageshow', restoreModel);
  home.querySelector('.home-model-tabs').hidden = false;

  // The globe behind the features: its script and data load when the section comes near.
  const media = home.querySelector('[data-home-media]');
  if (!media || !('IntersectionObserver' in window) || !('ResizeObserver' in window)) return;
  const approach = new IntersectionObserver(entries => {
    if (!entries.some(entry => entry.isIntersecting)) return;
    approach.disconnect();
    import('./home-globe.js?v=20261127b').then(({mountGlobe}) => mountGlobe(media)).catch(() => {});
  }, {rootMargin: '800px 0px'});
  approach.observe(media);
})();
