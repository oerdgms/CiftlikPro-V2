"""Shared module directory, herd workflows and manual dairy presentation."""
import re
from collections import defaultdict
from datetime import date, timedelta
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlencode, urlparse

import dairy_management as dairy
from text_search import matches as search_matches
import home_layout
import mobile_reference as ref

esc=ref.esc
MODULES = [
    ('reports','Besi Performansı','/performance','orange'),('animals','Görüntülü Analiz','/vision-analysis','green'),('ration','Rasyon','/rations','blue'),('paddocks','Padoklar','/paddocks','blue'),
    ('shield','Sağlık Yönetimi','/health','green'),('heart','Üreme','/reproduction-center','pink'),
    ('finance','Finans','/finance','orange'),('feeds','Yem & Stok','/feeds','blue'),
    ('jobs','Görevler','/?app_view=tasks','green'),('reports','Raporlar','/reports','blue'),
    ('settings','Ayarlar','/farm-profile','blue'),('milk','Süt & Laktasyon','/milk-center','blue'),
    ('farm','Tarım Yönetimi','/agriculture','green'),
    ('animals','Hayvan Arşivi','/archive/sold','orange'),('settings','Veri & Yedekleme','/backups','purple')]


def modules_markup(icon):
    tiles=''.join(f'<a href="{url}" class="cp-module-tile"><span class="cp-module-icon cp-module-{tone}">{ref.glyph(kind,icon)}</span><b>{label}</b></a>' for kind,label,url,tone in MODULES)
    return (
        '<section class="cp-module-directory cp-ref-modules" id="cpModuleDirectory">'
        '<header class="cp-shared-head"><div><h1>Modüller</h1><p>Tüm işlemler tek ekranda.</p></div></header>'
        '<label style="display:flex;justify-content:flex-end;align-items:center;gap:.5rem;margin:0 0 .7rem">'
        'Sıralama <select id="cpModuleSort"><option value="default">Varsayılan</option>'
        '<option value="az">A–Z</option></select></label><div class="cp-module-grid">'+tiles+'</div></section>'
        """<script>(function(){
        const select=document.getElementById('cpModuleSort'),grid=select.closest('section').querySelector('.cp-module-grid');
        const original=Array.from(grid.children), collator=new Intl.Collator('tr');
        const alphabetic=original.slice().sort((a,b)=>collator.compare(a.querySelector('b').textContent,b.querySelector('b').textContent));
        const key='cp-module-sort';
        try{if(localStorage.getItem(key)==='az')select.value='az';}catch(e){}
        function apply(){for(const tile of (select.value==='az'?alphabetic:original))grid.appendChild(tile);}
        select.addEventListener('change',()=>{apply();try{localStorage.setItem(key,select.value);}catch(e){}});
        apply();
        })();</script>"""
    )



def summary(ns, username):
    with ns['db']() as c:
        cards=ref.summary_cards(ns['dashboard_herd_counts'](c),ref.herd_records(ns,c))
    config=home_layout.load(ns,username);lookup={card['key']:card for card in cards}
    tiles=''.join(f'<a class="cp-shared-stat cp-bg-{lookup[key]["tone"]}" href="{esc(lookup[key]["url"])}"><span>{esc(lookup[key]["label"])}</span><b>{lookup[key]["count"]}</b></a>' for key in config['cards'])
    return '<section class="cp-wide-only cp-shared-summary"><header class="cp-shared-head"><h2>Sürü Özeti</h2></header><div class="cp-shared-stats">'+tiles+'</div></section>'


def _element_end(markup, tag, class_name):
    """Locate the complete KPI element, including nested classic card divs."""
    offsets = [0]
    for line in markup.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    class Slot(HTMLParser):
        depth = 0
        end = None
        def handle_starttag(self, name, attrs):
            if self.end is not None or name != tag:
                return
            if self.depth:
                self.depth += 1
            elif class_name in (dict(attrs).get('class') or '').split():
                self.depth = 1
        def handle_endtag(self, name):
            if self.end is not None or name != tag or not self.depth:
                return
            self.depth -= 1
            if not self.depth:
                line, column = self.getpos()
                self.end = markup.index('>', offsets[line - 1] + column) + 1
    slot = Slot()
    slot.feed(markup)
    return slot.end


def home_body(ns, body, username, icon):
    """Render greeting, totals and herd summary in order before first paint."""
    settings = ('<a class="cp-desktop-home-settings" href="/home-layout" '
                'aria-label="Ana Sayfa Düzeni" title="Ana Sayfa Düzeni">'
                + icon('settings') + '<span>Ana Sayfayı Düzenle</span></a>')
    body = body.replace('<div class="v122k-dashboard-tools">', settings + '<div class="v122k-dashboard-tools">', 1)
    herd = summary(ns, username)
    end = _element_end(body, 'section', 'v117-kpis') or _element_end(body, 'div', 'summary-grid')
    if end is not None:
        return body[:end] + herd + body[end:]
    return body + herd


def desktop_navigation(document, path, icon):
    """Keep the module directory available beside the configurable shortcuts."""
    marker = '<a data-qid="reports"'
    if marker not in document:
        return document
    current = ' aria-current="page"' if path == '/modules' else ''
    badge = ('<a class="cp-desktop-modules-badge" href="/modules"' + current + '>'
             + icon('modules') + '<span>Modüller</span></a>')
    return document.replace(marker, badge + marker, 1)


def herd_markup(ns, request_url, username='admin'):
    view=ref.herd_selection(ns,request_url)
    link=view['link'];selected=view['selected'];page=view['page'];size=view['size']
    def options(values,current):
        return ''.join(f'<option value="{esc(key)}" {"selected" if key==current else ""}>{esc(label)}</option>' for key,label in values)
    kinds=options([('all','Tüm hayvanlar'),('female','Dişi'),('male','Erkek'),('calf','Buzağı')],view['kind'])
    groups=options([('','Tüm durumlar'),('lactating','Sağmal / Laktasyonda'),('dry','Kuru'),('heifer','Düve'),('pregnant','Gebe'),('heat','Kızgın')],view['group'])
    pads=options([('','Tüm padoklar')]+[(p,p) for p in view['paddocks']],view['pad'])
    sort=options([('animal','Küpe no'),('age','Yaş'),('breed','Irk'),('paddock','Padok'),('status','Durum')],view['sort'])
    direction=options([('asc','Artan'),('desc','Azalan')],'desc' if view['reverse'] else 'asc')
    sizes=options([(str(n),str(n)+' kayıt') for n in (10,15,30)],str(size))
    chips=''.join(f'<a class="{"active" if view["group"]==key else ""}" href="{esc(link(group=key,page=1))}">{label}</a>' for key,label in [('','Tümü'),('lactating','Sağmal'),('dry','Kuru'),('heifer','Düve'),('pregnant','Gebe'),('heat','Kızgın')])
    rows=''
    for r in selected[(page-1)*size:page*size]:
        source=r['source'];sid=r['id'];url=('/animal' if source=='animal' else '/calf')+'?id='+str(sid)
        identity=f'<div class="herd-animal-cardhead"><a class="herd-photo" href="{url}">{ref.photo(r["list_photo"],r["tag"],False)}</a><div class="herd-identity"><a class="animal-tag-btn" href="{url}">{esc(r["tag"])}</a><div class="herd-animal-name">{esc(r.get("nickname"))}</div></div></div>'
        actions=f'<div class="cp-shared-actions cp-shared-row-actions"><a class="btn alt" href="{url}">Görüntüle</a><a class="btn alt" href="/{source}-edit?id={sid}">Düzenle</a><form method="post" action="/{source}-delete" onsubmit="return confirm(\'Bu hayvan ve bağlı kayıtları kalıcı olarak silinsin mi?\')"><input type="hidden" name="id" value="{sid}"><button class="btn red">Sil</button></form></div>'
        rows+=f'<tr><td data-label="Hayvan">{identity}</td><td data-label="Tür">{esc("Buzağı" if source=="calf" else r["gender"])}</td><td data-label="Irk">{esc(r.get("breed") or "—")}</td><td data-label="Padok">{esc(r.get("paddock") or "Padoksuz")}</td><td data-label="Yaş">{esc(ns["age_text"](r.get("birth_date")))}</td><td data-label="Durum"><div class="cp-shared-status" data-dairy-status="{esc(r["dairy_status"])}"><div class="cp-shared-badges">{ref.badges(r)}</div></div></td><td data-label="İşlemler">{actions}</td></tr>'
    rows=rows or '<tr><td colspan="7">Filtrelerine uygun hayvan bulunamadı.</td></tr>'
    pager=(f'<a class="btn alt" href="{esc(link(page=page-1))}">‹ Önceki</a>' if page>1 else '')+f'<span>Sayfa {page} / {view["pages"]}</span>'+(f'<a class="btn alt" href="{esc(link(page=page+1))}">Sonraki ›</a>' if page<view['pages'] else '')
    modes=''.join(f'<button type="button" data-herd-view-button="{key}" class="herd-view-button" aria-pressed="{str(ns["herd_view"](username)==key).lower()}">{label}</button>' for key,label in [('details','Ayrıntı'),('cards','Kart'),('compact','Kompakt')])
    advanced=f'''<details class="cp-herd-options"><summary>Liste ayarları <small>{size} kayıt</small><span aria-hidden="true">⌄</span></summary><div class="cp-herd-options-body"><label>Sıralama<select name="sort">{sort}</select></label><label>Sıra<select name="dir">{direction}</select></label><label>Göster<select name="per_page">{sizes}</select></label><a href="/dairy-status">Laktasyon Belirle ›</a><button class="btn" type="submit">Uygula</button></div></details>'''
    return f'''<section class="cp-wide-herd cp-wide-only"><header class="cp-shared-head cp-herd-header"><div><h1>Sürü Merkezi</h1><p>Sürünü ara, filtrele ve yönet.</p></div><div class="cp-shared-actions"><a class="btn" href="/animal-add">＋ Hayvan Ekle</a><a class="btn alt" href="/reports#animal-report">Rapor Al</a></div></header><nav class="cp-shared-chips">{chips}</nav><form class="card cp-shared-filter" method="get" action="/all-animals"><label class="cp-shared-search">Hayvan ara<input type="search" name="q" value="{esc(view['term'])}" placeholder="Küpe, ad, ırk veya padok"></label><label>Tür<select name="kind">{kinds}</select></label><label>Durum<select name="group">{groups}</select></label><label>Padok<select name="paddock">{pads}</select></label>{advanced}<div class="cp-shared-filter-actions"><button class="btn">Filtrele</button><a class="btn alt" href="/all-animals">Temizle</a></div></form><div class="cp-shared-result"><b role="status">{len(selected)} hayvan</b><div class="herd-view-switch">{modes}</div><nav class="cp-shared-actions"><a href="/archive/sold">Satılan</a><a href="/archive/slaughtered">Kesilen</a><a href="/archive/lost">Ölen / Kayıp</a></nav></div><section class="card cp-shared-list"><div class="cp-shared-table-scroll"><table class="herd-table cp-shared-herd-table"><thead><tr><th>Hayvan</th><th>Tür</th><th>Irk</th><th>Padok</th><th>Yaş</th><th>Durum</th><th>İşlemler</th></tr></thead><tbody>{rows}</tbody></table></div><nav class="cp-shared-pagination">{pager}</nav></section></section>'''


def milk_summary(c, animal, statuses=None):
    state=dairy.current_status(c,animal,statuses)
    today=date.today();daily=defaultdict(float)
    for row in c.execute('select measure_date,liters from milk where animal_id=? and measure_date<=?',(animal['id'],today.isoformat())):
        daily[row['measure_date']]+=float(row['liters'] or 0)
    def average(days):
        cutoff=(today-timedelta(days=days-1)).isoformat()
        values=[value for stamp,value in daily.items() if stamp>=cutoff]
        return sum(values)/len(values) if values else 0
    total=sum(value for stamp,value in daily.items() if stamp>=state['lactation_start']) if state['status']=='lactating' and state.get('lactation_start') else None
    return dict(state=state,today=daily.get(today.isoformat(),0),avg7=average(7),avg30=average(30),total=total,
        projected305=total/max(1,state['dim']+1)*305 if total is not None and state['dim'] is not None else None)


def dairy_card(ns, animal, summary, active=True):
    state=summary['state'];fmt=ns['fmt_date']
    values=[('Laktasyon Durumu',state['label']),('Başlangıç',fmt(state.get('lactation_start'))),('Laktasyon Sırası',state.get('lactation_number')),('Sağım Günü',str(state['dim'])+' gün' if state['dim'] is not None else None)]
    sid=str(animal['id'])
    actions='<div class="cp-shared-actions"><a class="btn" data-cp-state-url aria-haspopup="dialog" href="/animal-events?source=animal&amp;id='+sid+'">＋ Durum Ekle</a><a class="btn alt" data-cp-state-url aria-haspopup="dialog" href="/animal-events?source=animal&amp;id='+sid+'&amp;event=birth">Doğum Ekle</a></div>' if active else ''
    return '<section class="card cp-wide-only cp-wide-dairy"><header class="cp-shared-head"><h2>Laktasyon Durumu</h2>'+actions+'</header>'+ref.keyvalues(values)+'</section>'


def residence_document(ns, document, source, sid):
    """Decorate the retained desktop finance card, using the shared date rules."""
    with ns['db']() as c:
        table = 'calves' if source == 'calf' else 'animals'
        record = c.execute(f'select * from {table} where id=?',(sid,)).fetchone()
    if not record or 'cp-wide-residence' in document:
        return document
    block = '<div class="cp-wide-only cp-wide-residence">'+ref.residence_markup(dict(record))+'</div>'
    pattern = (r'(<section\b[^>]*data-animal-panel="finance"[^>]*>.*?<h2>.*?</h2>)'
               if source == 'animal' else r'(<h3>Finans Özeti</h3>)')
    return re.sub(pattern, lambda match: match.group(1)+block, document, count=1, flags=re.S)


def animal_document(ns, document, aid):
    with ns['db']() as c:
        animal=c.execute('select * from animals where id=?',(aid,)).fetchone()
        if not animal or animal['gender']!='Dişi':return document
        summary=milk_summary(c,animal)
        active=(animal['status'] or 'Aktif')=='Aktif' and not c.execute('select 1 from animal_losses where animal_id=?',(aid,)).fetchone()
    state=summary['state']
    metrics=[('Laktasyon Günü',str(state['dim'])+' gün' if state['dim'] is not None else '—'),('Bugün',f'{summary["today"]:.1f} L'),('7 Gün Ort.',f'{summary["avg7"]:.1f} L'),('Laktasyon Toplamı',f'{summary["total"]:.0f} L' if summary['total'] is not None else '—'),('305 Gün Tahmini',f'{summary["projected305"]:.0f} L' if summary['projected305'] is not None else '—')]
    metric_html='<div class="quick-metrics">'+''.join('<span class="pill">'+label+'<br><b>'+value+'</b></span>' for label,value in metrics)+'</div>'
    document=re.sub(r"<div class='quick-metrics'>.*?</div>",lambda m:metric_html if 'Laktasyon Günü' in m.group() else m.group(),document,flags=re.S)
    document=document.replace('DIM ve performans doğum/süt kayıtlarından otomatik hesaplanır.','Laktasyon durumu elle belirlenir. Başlangıç bilinmiyorsa sağım günü ve laktasyon tahmini gösterilmez.')
    return re.sub(r'(<main\b[^>]*>)',lambda m:m.group()+dairy_card(ns,animal,summary,active),document,count=1)


def milk_markup(ns, request_url):
    query=parse_qs(urlparse(request_url).query);group=(query.get('group') or ['lactating'])[0]
    if group not in ('all','lactating','dry','heifer','unknown','not_lactating'):group='lactating'
    term=(query.get('q') or [''])[0].strip()
    with ns['db']() as c:
        animals=c.execute("select * from animals a where gender='Dişi' and coalesce(status,'Aktif')='Aktif' and not exists(select 1 from animal_losses l where l.animal_id=a.id) order by tag").fetchall()
        statuses=dairy.status_rows(c)
        summaries=[(a,milk_summary(c,a,statuses)) for a in animals]
        selected=[(a,sm) for a,sm in summaries if group=='all' or sm['state']['status']==group]
        today_rows={r['animal_id']:dict(r) for r in c.execute('select * from milk where measure_date=? order by id',(date.today().isoformat(),))}
    lactating=sum(sm['state']['status']=='lactating' for a,sm in summaries)
    unknown=sum(sm['state']['status']=='unknown' for a,sm in summaries)
    total=sum(sm['today'] for a,sm in summaries)
    options=''.join(f'<option value="{key}" {"selected" if group==key else ""}>{label}</option>' for key,label in [('lactating','Laktasyonda / Sağmal'),('all','Tüm aktif dişiler'),('dry','Kuru'),('heifer','Düve'),('unknown','Belirtilmedi'),('not_lactating','Laktasyonda değil')])
    def liters(value):
        return f'{float(value):.1f}'.replace('.',',')+' L' if value is not None else '—'
    cards='';matching=0
    labels={'lactating':'Sağmal','dry':'Kuru','heifer':'Düve','unknown':'Belirtilmedi','not_lactating':'Sağılmıyor'}
    for animal,sm in selected:
        aid=animal['id'];state=sm['state'];entry=today_rows.get(aid,{})
        words=[animal[key] or '' for key in ('tag','nickname','paddock','breed')]
        visible=search_matches(term,*words);matching+=int(visible)
        meta=[animal['nickname'] or '',animal['paddock'] or 'Padoksuz',str(state['dim'])+' gün sağım' if state['dim'] is not None else 'Sağım günü —']
        fields=''
        for field,label in [('morning','Sabah'),('evening','Akşam')]:
            value=entry.get(field+'_liters')
            fields+=f'<label class="cp-milk-reading"><span>{label} <small>(L)</small></span><span class="cp-milk-input"><input class="milk-entry" type="number" min="0" step="any" inputmode="decimal" enterkeyhint="next" name="{field}_{aid}" value="{esc(str(value)) if value is not None else ""}" placeholder="0,0" aria-label="{esc(animal["tag"])} {label} litre"><span aria-hidden="true">L</span></span></label>'
        stats=[('7 gün ort.',sm['avg7']),('30 gün ort.',sm['avg30']),('Laktasyon toplamı',sm['total'])]
        cards+=f'''<article class="cp-milk-animal" data-milk-animal="{aid}" data-search="{esc(' '.join(words))}" data-milk-saved-total="{sm['today']:.8f}" data-milk-has-entry="{int(aid in today_rows)}"{'' if visible else ' hidden'}>
          <header class="cp-milk-identity"><div><a href="/animal?id={aid}"><b>{esc(animal['tag'])}</b></a><small>{esc(' · '.join(filter(None,meta)))}</small></div><a class="cp-milk-state cp-milk-state-{state['status']}" href="/dairy-status?animal={aid}" aria-label="{esc(animal['tag'])} laktasyon durumunu düzenle: {esc(state['label'])}">{esc(labels[state['status']])}</a></header>
          <div class="cp-milk-readings">{fields}</div><div class="cp-milk-daily"><span data-milk-total-label>Günlük toplam</span><output data-milk-row-total>{liters(sm['today'])}</output><small data-milk-unsaved hidden>Kaydedilmedi</small></div>
          <details class="cp-milk-details"><summary>Ortalamalar <span aria-hidden="true">⌄</span></summary><div class="cp-milk-statistics">{''.join('<div><small>'+label+'</small><b>'+liters(value)+'</b></div>' for label,value in stats)}</div><p>Kaydedilmiş süt kayıtları</p></details>
          </article>'''
    empty='<div class="cp-milk-empty" data-milk-empty'+(' hidden' if matching else '')+'><b>Bu listede hayvan bulunamadı.</b><p>Aramayı temizleyebilir, farklı bir durum seçebilir veya sağmal listesini düzenleyebilirsin.</p></div>'
    selected_total=sum(sm['today'] for _,sm in selected)
    return f'''<link rel="stylesheet" href="/app-assets/milk-entry.css?v=2.0.41"><section class="cp-shared-milk cp-milk-workspace"><header class="cp-shared-head"><div><h1>Günlük Süt Girişi</h1><p>Sabah ve akşam sağımını aynı yerden kaydet.</p></div><a class="btn alt" href="/dairy-status">Sağmal Listesi</a></header>
      <div class="cp-milk-kpis"><article class="card"><small>Sağmal</small><b data-milk-lactating>{lactating}</b></article><article class="card"><small>Durumu belirtilmedi</small><b>{unknown}</b></article><article class="card"><small>Bugünkü süt · tüm dişiler</small><b>{liters(total)}</b></article></div>
      <form method="get" action="/milk-center" class="card cp-milk-filter"><label class="cp-milk-search">Hayvan ara<input type="search" name="q" value="{esc(term)}" placeholder="Küpe, ad veya padok" autocomplete="off" data-milk-search></label><label class="cp-milk-group">Göster<select name="group">{options}</select></label><button class="btn alt" type="submit">Listele</button><b role="status" data-milk-visible-count>{matching} hayvan</b></form>
      <form method="post" action="/milk-center" class="cp-milk-entry-form" data-milk-entry-form data-submit-lock="1"><input type="hidden" name="measure_date" value="{date.today().isoformat()}">
      <div class="cp-milk-list-head"><h2>Sağım kayıtları</h2><time datetime="{date.today().isoformat()}">{esc(ns['fmt_date'](date.today().isoformat()))}</time></div><div class="cp-milk-animals">{cards}{empty}</div>
      <footer class="cp-milk-savebar" data-milk-savebar{'' if selected else ' hidden'}><div><span>Liste toplamı <b data-milk-list-total>{liters(selected_total)}</b></span><small data-milk-save-status>{len(selected)} hayvanlık liste · Değişiklik yok</small></div><button class="btn" type="submit" data-milk-save>Sütleri Kaydet</button></footer></form>
      <details class="cp-milk-help"><summary>Süt ve laktasyon bilgileri</summary><p>Sağmal sayısı kaydettiğin manuel durumu kullanır. Başlangıç bilinmiyorsa sağım günü ve laktasyon toplamı boş kalır. Ortalamalar yalnız süt girilmiş günlerden hesaplanır. Yeni süt girişi laktasyon durumunu değiştirmez.</p></details></section><script src="/app-assets/milk-entry.js?v=2.0.41" defer></script>'''


def install(ns, icon):
    app=ns['App'];original_get=app.do_GET
    def do_GET(self):
        parsed=urlparse(self.path);query=parse_qs(parsed.query)
        modules=parsed.path=='/modules' or (parsed.path=='/' and query.get('app_view')==['modules'])
        if not modules and parsed.path!='/milk-center':return original_get(self)
        if not self.require():return
        ok,_,message=ns['license_status']()
        if not ok:return self.redirect('/license',message)
        body=modules_markup(icon) if modules else milk_markup(ns,self.path)
        title='Modüller' if modules else 'Süt & Laktasyon'
        path='/modules' if modules else '/milk-center'
        return self.send_html(ns['page'](title,body,path,self.user()['username'],(query.get('msg') or [''])[0]))
    app.do_GET=do_GET
