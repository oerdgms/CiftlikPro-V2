(() => {
  const paths = {
    vaccine:'M9 6l9 9M16 3l5 5M18 6l-4 4M10 7l-6 6 7 7 6-6M7 17l-5 5M8 10l3 3',
    dry:'M4 10a8 8 0 1 1 2 8M4 4v6h6M12 8v5l3 2',
    loss:'M12 21L4 13C-2 6 7 0 12 7c5-7 14-1 8 6zM12 10v3m0 3v.1',
    edit:'M4 16L16 4l4 4L8 20H4zM14 6l4 4',
    trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
    view:'M2 12Q12 -3 22 12Q12 27 2 12ZM15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0',
    print:'M6 8V3h12v5M6 17H3V8h18v9h-3M6 14h12v7H6zM17 11h1',
    file:'M5 3h9l5 5v13H5zM14 3v6h5M9 13h6M9 17h5',
    pause:'M8 5v14M16 5v14',
    play:'M6 4l13 8-13 8z',
    move:'M3 7h17l-4-4M21 17H4l4 4',
    menu:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z'
  };
  const icon = key => '<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="'+paths[key]+'"/></svg>';
  function showPanel(trigger, panel, title, subject, restore) {
    const modal = document.createElement('dialog');
    modal.className = 'preg-sheet';
    modal.innerHTML = '<div class="preg-title"><div><small></small><strong></strong></div><button type="button" aria-label="Kapat" autofocus>×</button></div>';
    modal.querySelector('small').textContent = title;
    modal.querySelector('strong').textContent = subject;
    modal.setAttribute('aria-label', title+' '+subject);
    modal.append(panel);
    document.body.append(modal);
    panel.hidden=false;
    trigger.setAttribute('aria-expanded','true');
    modal.querySelector('button').onclick=()=>modal.close();
    modal.onclick=ev=>{
      if(ev.target!==modal)return;
      const r=modal.getBoundingClientRect();
      if(ev.clientX<r.left||ev.clientX>r.right||ev.clientY<r.top||ev.clientY>r.bottom)modal.close();
    };
    modal.onclose=()=>{
      if (restore) restore();
      trigger.setAttribute('aria-expanded','false');
      modal.remove();
    };
    trigger.focus({preventScroll:true});
    modal.showModal();
    return modal;
  }
  document.addEventListener('click', e => {
    const trigger = e.target.closest('.preg-trigger');
    if (!trigger) return;
    e.preventDefault();
    e.stopPropagation();
    const panel = trigger.nextElementSibling;
    if (!panel.dataset.ready) {
      for (const item of [...panel.children]) {
        const dry = item.matches('form');
        const kind = dry ? 'dry' : item.matches('.cp-loss') ? 'loss' : 'vaccine';
        const button = item.querySelector(dry ? 'button' : 'summary');
        if (!button) continue;
        const title = button.textContent.trim().replace(/^(↩|🌾)\s*/u,'');
        const [name,product] = title.split(' · ');
        button.className = 'preg-tile '+kind;
        button.innerHTML = icon(kind)+'<span></span><i aria-hidden="true">›</i>';
        const label = button.querySelector('span');
        label.textContent = name;
        if (product) label.append(Object.assign(document.createElement('small'),{textContent:product}));
        if (!dry) item.addEventListener('toggle',()=>{
          if(item.open) for(const other of panel.querySelectorAll(':scope > details')) if(other!==item) other.open=false;
        });
      }
      panel.dataset.ready='1';
    }
    showPanel(trigger,panel,'Gebelik işlemleri',trigger.dataset.tag,()=>{
      panel.hidden=true;
      panel.querySelectorAll('details').forEach(d=>d.open=false);
      trigger.after(panel);
    });
  },true);
  document.querySelectorAll('.preg-trigger').forEach(b=>b.insertAdjacentHTML('afterbegin',icon('menu')));
  const text = el => el?.textContent.trim().replace(/\s+/g,' ') || '';
  const controls = host => [...host.querySelectorAll('a[href],button')].filter(el=>!el.closest('[hidden]') || el.closest('.health-plan-controls'));
  const groups = '.cp-ref-row-options,.cp-shared-row-actions,.row-actions,.paddock-row-actions,.perf-row-actions,.agri-row-actions,.finance-table .finance-actions,#feed-catalog-table tr td:last-child';
  const triggers = '.hc-more>summary,.health-more-toggle,.cp-repro-more>summary,.cp-row-toggle';
  function decorate(button, compact) {
    button.classList.add('cp-panel-open');
    button.setAttribute('aria-haspopup','dialog');
    button.setAttribute('aria-expanded','false');
    button.innerHTML=icon('menu');
    if (!compact) button.append(Object.assign(document.createElement('span'),{className:'cp-panel-label',textContent:'İşlemler'}));
    if (!button.hasAttribute('aria-label')) button.setAttribute('aria-label','İşlemler');
    button.title=button.getAttribute('aria-label');
    const tag=text(button.closest('tr,article')?.querySelector('.animal-tag-btn,.cp-ref-animal-open b,.paddock-tag-link,.perf-animal-cell b'));
    if(tag)button.setAttribute('aria-label',tag+' işlemleri');
  }
  function setup(root) {
    for (const button of root.querySelectorAll(triggers)) {
      if (!button.classList.contains('cp-panel-open')) decorate(button,!button.closest('.cp-repro-more'));
    }
    for (const host of root.querySelectorAll(groups)) {
      if (host.matches('.cp-panel-host') || host.closest('.cp-existing-actions,.cp-record,.cp-panel-source') || controls(host).length<2 ||
          host.querySelector('select,textarea,input:not([type=hidden])')) continue;
      const button=document.createElement('button');
      button.type='button';
      decorate(button,host.matches('.cp-ref-row-options'));
      const source=document.createElement('div');
      source.className='cp-panel-source';
      while(host.firstChild) source.append(host.firstChild);
      host.append(button,source);
      host.classList.add('cp-panel-host');
    }
  }
  function init() {
    setup(document);
    const main=document.querySelector('main.main') || document.body;
    new MutationObserver(records=>{
      for (const record of records) for (const node of record.addedNodes) {
        if (node.nodeType!==1 || node.closest('.cp-panel-source,.preg-sheet')) continue;
        if (node.matches(triggers+','+groups)) setup(node.parentElement || node);
        else if(node.childElementCount) setup(node);
      }
    }).observe(main,{childList:true,subtree:true});
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',()=>queueMicrotask(init));
  else setTimeout(init,0);

  window.cpAnimalActions=(trigger,subject,choices)=>{
    const panel=document.createElement('div');
    panel.className='cp-extra-actions';
    for(const [label,run,note] of choices) tile(panel,label,run,false,note);
    showPanel(trigger,panel,'Hayvan işlemleri',subject);
  };
  function tile(panel,label,run,disabled=false,note='') {
    const kind = /sil|kaldır|geri al|iptal/i.test(label) ? 'trash'
      : /düzenle/i.test(label) ? 'edit' : /duraklat/i.test(label) ? 'pause'
      : /devam/i.test(label) ? 'play' : /taşı/i.test(label) ? 'move'
      : /yazdır/i.test(label) ? 'print' : /pdf/i.test(label) ? 'file' : 'view';
    const button=document.createElement('button');
    button.type='button';
    button.className='preg-tile '+(kind==='trash'?'loss':['edit','pause'].includes(kind)?'dry':'');
    button.innerHTML=icon(kind)+'<span></span><i aria-hidden="true">›</i>';
    button.querySelector('span').textContent=label;
    if(note) button.querySelector('span').append(Object.assign(document.createElement('small'),{textContent:note}));
    button.disabled=disabled;
    button.onclick=()=>{
      button.closest('dialog').close();
      run();
    };
    panel.append(button);
  }
  document.addEventListener('click',event=>{
    const trigger=event.target.closest('.cp-panel-open');
    if (!trigger) return;
    const row=trigger.closest('tr');
    const card=trigger.closest('article,.health-plan-card');
    const mobileRow=trigger.matches('.cp-row-toggle');
    const host=mobileRow ? row.querySelector('.cp-existing-actions') : trigger.nextElementSibling;
    if(!host) return;
    const panel=document.createElement('div');
    panel.className='cp-extra-actions';
    const finance=row?.closest('.finance-table');
    let title='Kayıt işlemleri',subject='';
    if(row){
      const first=row.cells[0];
      subject=text(first.querySelector('.animal-tag-btn')) || text(first.querySelector('b,a')) || text(first);
      if(finance){
        title='Finans işlemleri';
        const desc=row.cells[3].cloneNode(true);
        desc.querySelector('.cp-finance-meta')?.remove();
        subject=[text(desc),text(row.cells[8])].filter(Boolean).join(' · ');
      }else if(row.closest('#feed-catalog-table')) title='Yem işlemleri';
      else if(row.querySelector('.agri-row-actions')) title='Tarım işlemleri';
      else if(row.querySelector('.paddock-row-actions,.cp-shared-row-actions,.perf-row-actions,.row-actions')) title='Hayvan işlemleri';
    }else if(card?.matches('.cp-ref-animal-row')){
      title='Hayvan işlemleri';subject=text(card.querySelector('.cp-ref-animal-open b'));
    }else if(trigger.closest('.cp-repro-more')){
      title='Diğer işlemler';subject='Üreme Merkezi';
    }else{
      title='Sağlık işlemleri';
      subject=trigger.closest('.hc-output')?'Rapor çıktıları':
        [text(card?.querySelector('b')), text(card?.querySelector('.hc-task-subject b,.hc-history-title small,.hc-patient-body small,.hc-program-card small'))].filter(Boolean).join(' · ');
    }
    if(mobileRow){
      tile(panel,row.classList.contains('cp-row-open')?'Ayrıntıları gizle':'Kayıt ayrıntılarını göster',()=>row.classList.toggle('cp-row-open'));
    }
    for(const original of controls(host)){
      const label=original.title || text(original).replace(/^[^\p{L}\p{N}]+/u,'') || original.getAttribute('aria-label');
      if(label) tile(panel,label,()=>{if(original.isConnected) original.click()},original.disabled);
    }
    if(!panel.childElementCount)return;
    event.preventDefault();
    event.stopImmediatePropagation();
    showPanel(trigger,panel,title,subject.slice(0,120));
  },true);
})();
