(() => {
  const box = document.querySelector('#erp-feed-slot #quick-feed-add');
  if (!box) return;
  const form = box.querySelector('#quick-feed-form');
  const list = box.querySelector('#quick-feed-results');
  const search = box.querySelector('#quick-feed-search');
  const qty = form.querySelector('#quick-feed-qty');
  const submit = form.querySelector('#quick-feed-submit');
  const desktop = matchMedia('(min-width:901px)');
  const key = 'cp-feed-position:' + (new URLSearchParams(location.search).get('farm') || '') + ':' + form.elements.ration_id.value;
  const dialog = document.createElement('dialog');
  dialog.id = 'feed-quantity';
  dialog.setAttribute('aria-label','Rasyona yem ekle');
  dialog.innerHTML = '<header><strong>Yem Havuzu</strong><button type="button" aria-label="Kapat">×</button></header>';
  document.body.append(dialog);
  const slot = box.parentElement;
  const layout = slot.closest('.erp-ration-layout');
  const toggle = document.createElement('button');
  toggle.type = 'button';
  toggle.className = 'btn alt cp-profile-toggle';
  toggle.textContent = 'Hayvan Profili ▾';
  toggle.setAttribute('aria-expanded','false');
  toggle.onclick = () => {
    const expanded = layout.classList.toggle('cp-profile-visible');
    toggle.setAttribute('aria-expanded', String(expanded));
    toggle.textContent = expanded ? 'Profili Gizle ▴' : 'Hayvan Profili ▾';
  };
  document.querySelector('.ration-title-actions')?.prepend(toggle);
  const center = layout.querySelector('.erp-ration-center');
  const align = () => {
    const rect = center.getBoundingClientRect();
    layout.style.setProperty('--cp-left',rect.left+'px');
    layout.style.setProperty('--cp-width',rect.width+'px');
    layout.style.setProperty('--cp-top',layout.closest('.main').offsetTop+'px');
  };
  new ResizeObserver(align).observe(center);
  window.addEventListener('resize',align);
  requestAnimationFrame(() => requestAnimationFrame(() => {
    align();
    document.documentElement.classList.add('cp-wb-ready');
  }));
  const open = () => {
    if (!desktop.matches || dialog.open) return;
    box.open = true;
    dialog.showModal();
    search.focus();
    search.select();
  };
  document.addEventListener('click', e => {
    if (!desktop.matches || !e.target.closest('.wb2-desktop-add,#wb2-add-feed,#ration-workbench .workbench-actions button')) return;
    e.preventDefault();
    e.stopPropagation();
    open();
  },true);
  function place() {
    dialog.close();
    layout.classList.toggle('cp-wide',desktop.matches);
    if (desktop.matches) dialog.append(box);
    else slot.append(box);
  }
  place();
  desktop.addEventListener('change',place);
  const close = () => dialog.close();
  dialog.querySelector('button').onclick = close;
  dialog.addEventListener('click', e => {
    if (e.target !== dialog || !e.detail) return;
    const r = dialog.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) close();
  });
  const unit = document.createElement('label');
  unit.htmlFor = qty.id;
  unit.textContent = 'Miktar · kg / baş / gün';
  form.querySelector('.ration-stepper').before(unit);
  const reset = () => {
    form.classList.remove('has-feed');
    list.querySelector('.selected')?.classList.remove('selected');
    submit.disabled = true;
    box.querySelector('#quick-feed-id').value = '';
  };
  search.addEventListener('input',reset);
  box.querySelectorAll('.quick-filter').forEach(b=>b.addEventListener('click',reset));
  dialog.addEventListener('close',reset);
  list.addEventListener('click', e => {
    const row = e.target.closest('.quick-feed-result');
    if (!row || !desktop.matches) return;
    const existing = document.querySelector('.ration-row[data-feed-id="' + row.dataset.feedId + '"]');
    submit.textContent = existing ? 'Miktarı güncelle' : 'Rasyona ekle';
    form.classList.add('has-feed');
    qty.focus({preventScroll:true});
    qty.select();
  });
  document.addEventListener('submit', e => {
    if (e.target !== form || !dialog.open) return;
    try {
      sessionStorage.setItem(key, JSON.stringify({at:Date.now(), y:scrollY, top:list.scrollTop, q:search.value}));
    } catch (_) {}
    setTimeout(() => { if (!e.defaultPrevented) submit.disabled = true; }, 0);
  }, true);
  window.addEventListener('pageshow', () => {
    if (dialog.open) submit.disabled = false;
    let pos;
    try {
      pos = JSON.parse(sessionStorage.getItem(key));
      sessionStorage.removeItem(key);
    } catch (_) { return; }
    if (!desktop.matches || !pos || Date.now()-pos.at > 90000) return;
    open();
    search.value = pos.q;
    search.dispatchEvent(new Event('input',{bubbles:true}));
    requestAnimationFrame(() => {
      list.scrollTop = pos.top;
      search.select();
      window.scrollTo({top:pos.y,behavior:'instant'});

    });
  });
})();
