"""Shared row-local picker for new and existing feed invoices."""
SCRIPT = r"""
function attachInvoiceSearch(row){
  const select=row.querySelector('.ffi-feed,.feed'),label=select.parentElement;
  label.style.cssText='grid-column:1/-1;min-width:0;display:block';
  select.style.cssText='width:100%;max-width:100%;min-width:0';
  const box=document.createElement('div');
  box.style.cssText='grid-column:1/-1;min-width:0';
  label.before(box);
  box.append(label);
  const input=document.createElement('input'),results=document.createElement('div');
  input.type='search';input.autocomplete='off';input.placeholder='Yem adı veya kodu ara…';
  input.setAttribute('aria-label','Yem adı veya kodu ara');
  input.style.cssText='width:100%;min-width:0;box-sizing:border-box;margin:4px 0';
  results.style.cssText='max-height:190px;overflow:auto;background:white';
  results.setAttribute('aria-live','polite');
  box.prepend(input,results);
  const norm=s=>s.toLocaleLowerCase('tr-TR').replace(/ı/g,'i').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim();
  const options=Array.from(select.options).filter(o=>o.value).map(o=>[o,norm(o.text)]);
  function clear(){input.value='';results.replaceChildren()}
  function choose(o){
    select.value=o.value;clear();select.dispatchEvent(new Event('change',{bubbles:true}));
    row.querySelector('.ffi-qty,.qty').focus();
  }
  input.oninput=()=>{
    results.replaceChildren();
    const term=norm(input.value);if(!term)return;
    const words=term.split(' ');
    const matches=options.filter(([,name])=>words.every(w=>name.includes(w)));
    if(!matches.length){results.textContent='Yem bulunamadı.';return}
    for(const [o] of matches){
      const btn=document.createElement('button');btn.type='button';btn.textContent=o.text;
      btn.style.cssText='display:block;width:100%;text-align:left;white-space:normal;padding:10px;background:white;color:#126143;border:0;border-bottom:1px solid #dae8df;cursor:pointer';
      btn.onclick=()=>choose(o);results.append(btn);
    }
  };
  input.onkeydown=e=>{
    if(e.key==='Escape'){e.preventDefault();clear()}
    if(e.key==='Enter'||e.key==='ArrowDown'){
      e.preventDefault();const first=results.firstElementChild;
      if(first){if(e.key==='Enter'&&results.childElementCount===1)first.click();else first.focus()}
    }
  };
  select.addEventListener('change',clear);
}
"""
