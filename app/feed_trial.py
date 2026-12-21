"""Read-only, per-animal daily ration scenarios on the existing feed card."""
import json
from html import escape

KEYS = 'dm_pct cp_pct me_mcal_kg ndf_pct effective_ndf_pct starch_pct'.split()


def panel(c, feed):
    rows = []
    for r in c.execute('select id,name,'+','.join(KEYS)+' from feed_catalog where active=1 order by name'):
        rows.append([r['name'], *[float(r[k] or 0) for k in KEYS]])
    known = {('5810','890'):(.90,.52),('5711','194'):(.99,.51)}
    minerals = next((v for (code,lot),v in known.items() if feed['name'].startswith('CP Yem · '+code+' · ')
                     and ('Parti '+lot) in (feed['source'] or '')),None)
    payload = json.dumps([rows,minerals],allow_nan=False).replace('<',r'\u003c')
    source = escape(feed['source'] or 'Kaynak belirtilmedi')
    return f"""<details class="card" id="trialFeed" style="margin-bottom:14px" {'open' if minerals else ''}>
<summary style="cursor:pointer;color:#08654a"><b>Besin kaynakları ve deneme rasyonu</b></summary>
<p>{escape(feed['name'])} · {source}</p>
<p>🟢 Doğrulanmış: etiket veya laboratuvar belgesiyle eşleşen değerler.
🔵 Hesaplanmış: kuru madde dönüşümü veya tahmini enerji.
🟠 Referans tahmini: seçtiğiniz benzer yemden alınan değerler.</p>
<p>Analizleri aşağıdaki yem kartından okur. Eksik alanlar için benzer bir ürün seçebilirsiniz.
Bu deneme kaydedilmez ve padoklara atanmaz.</p>
<div id="trialValues"></div>
<label>Benzer yem (yalnızca eksik değerler)<select style="width:100%" id="trialRef"><option value="">Referans seçilmedi</option></select></label>
<div id="trialMix"></div>
<button type="button" class="btn alt" id="trialPlus">+ Başka yem ekle</button>
<div aria-live="polite" style="margin-top:12px;padding:12px;background:#fff4df;color:#693b0d;border-radius:10px" id="trialTotals"></div>
</details><script>document.addEventListener('DOMContentLoaded',()=>{{
const [feeds,minerals]={payload};
""" + SCRIPT


SCRIPT = """
const by=id=>document.getElementById(id),form=document.querySelector('form[action="/feed/edit"]');
if(!form)return;
const read=k=>Number(form.elements.namedItem(k)?.value)||0,ref=by('trialRef'),mix=by('trialMix');
const labels=['KM %','HP % KM','ME Mcal/kg KM','NDF % KM','eNDF etkinliği %','Nişasta % KM'];
const fmt=x=>x.toLocaleString('tr-TR',{maximumFractionDigits:3});
const fill=s=>feeds.forEach(([name],i)=>s.add(new Option(name,i)));
feeds.forEach(([name,dm,hp,me,ndf,eff,starch],i)=>{
 if(ndf>0&&eff>0&&starch>0&&ndf+starch<=100&&eff<=100)ref.add(new Option(name,i))
});
function add(base){
 const row=document.createElement('div');
 row.style.cssText='display:flex;gap:6px;align-items:center;margin:10px 0;flex-wrap:wrap';
 row.innerHTML='<select aria-label="Yem" style="flex:1;min-width:120px;max-width:100%"></select><input aria-label="Günlük kilogram" type="number" min="0" step="0.01" style="width:90px"> kg/baş/gün';
 const s=row.querySelector('select');
 if(base){s.add(new Option(form.elements.namedItem('name').value));s.disabled=true}
 else {s.add(new Option('Yem seçin',''));fill(s);const b=document.createElement('button');b.type='button';b.className='btn alt';b.textContent='Sil';b.onclick=()=>{row.remove();calc()};row.append(b)}
 mix.append(row)
}
function calc(){
 const dm=read('dm_pct'),hp=read('label_cp_pct_as_fed'),fat=read('label_fat_pct_as_fed'),ash=read('label_ash_pct_as_fed'),fiber=read('label_crude_fiber_pct_as_fed'),energy=read('label_me_kcal_kg_as_fed');
 const estimated=dm>ash && Math.min(hp,fat,ash,fiber)>0 && hp+fat+ash+fiber<=dm ? 32.6*(dm-ash)+4.55*hp+35.17*fat-40.37*fiber : 0;
 const v=[dm,dm&&hp?100*hp/dm:read('cp_pct'),dm&&energy?energy/(10*dm):read('me_mcal_kg'),read('ndf_pct'),read('effective_ndf_pct'),read('starch_pct')];
 const origin=v.map(()=> 'Kart girişi');
 if(dm&&hp)origin[1]='🔵 Etiketten';
 if(dm&&energy)origin[2]='🔵 Etiketten';
 if(!v[2]&&estimated>0){v[2]=estimated/(10*dm);origin[2]='🔵 TS 9610 tahmini · '+fmt(estimated)+' kcal/kg ürün'}
 const other=ref.value===''?null:feeds[+ref.value];
 if(other)for(let i=1;i<v.length;i++)if(!v[i]&&other[i+1]>0){v[i]=other[i+1];origin[i]='🟠 Referans tahmini'}
 const values=by('trialValues');values.replaceChildren();
 function line(t){const p=document.createElement('p');p.textContent=t;values.append(p)}
 if(minerals)line('🟢 Çuval etiketi · HP %17 · Ca %'+fmt(minerals[0])+' · P %'+fmt(minerals[1]));
 if(minerals&&dm>0)line('🔵 KM bazında Ca %'+fmt(100*minerals[0]/dm)+' · P %'+fmt(100*minerals[1]/dm));
 v.forEach((x,i)=>line(labels[i]+': '+(x>0?fmt(x)+' · '+origin[i]:'Eksik')));
 let dry=0,protein=0,me=0,ndf=0,endf=0,starch=0;
 const output=by('trialTotals');
 output.textContent='Deneme · Günlük miktarları girin. Kesin reçete değildir.';
 for(const row of mix.children){
 const s=row.querySelector('select'),kg=+row.querySelector('input').value;
 if(!(kg>0)&&!s.disabled&&s.value==='')continue;
 if(!(kg>0)||(!s.disabled&&s.value===''))return;
 const x=s.disabled?v:feeds[+s.value].slice(1);
 const missing=labels.filter((_,i)=>!(x[i]>0&&x[i]<=(i===2?10:100)));
 if(missing.length){output.textContent='Deneme · '+s.selectedOptions[0].text+' — Eksik veya geçersiz: '+missing.join(', ');return}
 if(x[3]+x[5]>100){output.textContent='Deneme durdu · '+s.selectedOptions[0].text+' — NDF ve nişasta toplamı %100 üzerinde. Analizi kontrol edin.';return}
 const d=kg*x[0]/100;dry+=d;protein+=d*x[1];me+=d*x[2];ndf+=d*x[3];endf+=d*x[3]*x[4]/100;starch+=d*x[5]
 }
 output.textContent='Deneme · Kesin reçete değildir. Günlük KM '+fmt(dry)+' kg · ME '+fmt(me)+' Mcal · KM bazında HP %'+fmt(protein/dry)+' · NDF %'+fmt(ndf/dry)+' · eNDF %'+fmt(endf/dry)+' · Nişasta %'+fmt(starch/dry)
}
add(true);by('trialPlus').onclick=()=>add(false);
by('trialFeed').addEventListener('input',calc);form.addEventListener('input',calc);calc();
});</script>"""
