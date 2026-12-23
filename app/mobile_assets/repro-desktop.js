/* Keep the original filter, search and form handlers as the source of record visibility. */
window.addEventListener('DOMContentLoaded',()=>setTimeout(()=>{
  if (!matchMedia('(min-width:901px)').matches) return;
  const board=document.querySelector('.repro-board-compact');
  const search=document.querySelector('#reproSearch'), pad=document.querySelector('#reproPaddock');
  const modes=document.querySelector('.repro-mode-switch');
  if (!board || !search || !pad || !modes) return;
  const toolbar=search.closest('.v118-toolbar');
  toolbar.prepend(modes);
  search.setAttribute('aria-label','Hayvan ara');
  pad.setAttribute('aria-label','Padok');
  const reset=document.createElement('button');
  reset.type='button';reset.className='btn alt repro-clear';reset.textContent='Temizle';
  toolbar.append(reset);
  const note=document.querySelector('.repro-population-note');
  if(note) board.after(note);
  const empty=document.createElement('div');
  empty.className='card repro-no-results';empty.setAttribute('role','status');
  empty.textContent='Bu seçimde hayvan bulunamadı.';
  board.append(empty);
  const sections=[...board.querySelectorAll('.repro-column')].map(el=>({
    el, key:el.dataset.reproSection, toggle:el.querySelector('.repro-toggle'),
    cards:[...el.querySelectorAll('.repro-card')]
  }));
  function expand(group,open){
    group.el.classList.toggle('desk-closed',!open);
    group.toggle.setAttribute('aria-expanded',String(open));
  }
  for(const g of sections){
    g.toggle.addEventListener('click',()=>expand(g,g.el.classList.contains('desk-closed')));
  }
  function refresh(){
    const stage=document.querySelector('.repro-mode-group:not([hidden]) [data-repro-filter].active')?.dataset.reproFilter || 'all';
    const filtering=!!(search.value.trim() || pad.value);
    for(const group of sections){
      const matches=group.cards.filter(card=>!card.hidden);
      group.count=matches.length;
      group.el.classList.toggle('desk-empty',!group.count);
      group.toggle.querySelector('b').textContent=group.count;
    }
    const visible=sections.filter(g=>!g.el.hidden && g.count);
    const selected=visible.find(g=>g.cards.some(c=>!c.hidden && c.classList.contains('selected')));
    const detail=document.querySelector('.repro-detail');
    if(detail) detail.hidden=!selected;
    const requested=new URLSearchParams(location.search).has('animal');
    const initial=(requested && selected) || visible.find(g=>g.el.dataset.mobileOpen==='1') || visible[0];
    empty.hidden=!!visible.length;
    for(const g of visible) expand(g,filtering || stage!=='all' || g===initial);
    document.querySelectorAll('.repro-mode-button,.repro-mode-group [data-repro-filter]').forEach(b=>b.setAttribute('aria-pressed',String(b.classList.contains('active'))));
    reset.disabled=!filtering && stage==='all';
  }
  reset.onclick=()=>{
    search.value='';pad.value='';
    document.querySelector('[data-repro-mode="tracking"]').click();
    search.dispatchEvent(new Event('input',{bubbles:true}));
    search.focus();
  };
  search.addEventListener('input',refresh);
  pad.addEventListener('change',refresh);
  document.addEventListener('click',e=>{if(e.target.closest('[data-repro-filter],[data-repro-mode]'))refresh()});
  window.addEventListener('resize',()=>sections.forEach(g=>g.toggle.setAttribute('aria-expanded',String(!g.el.classList.contains('desk-closed')))));
  board.classList.add('desk-ready');
  refresh();
},0),{once:true});
