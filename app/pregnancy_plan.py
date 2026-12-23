"""Per-farm reminder defaults and per-pregnancy overrides."""
from datetime import date,timedelta
from html import escape

NAMES={'kol':'Kolibin RC Neo','rot':'Rotavec Corona','custom':'Özel protokol','off':'Kapalı'}
DEFAULT=('kol','',42,0)
def init(c):
    c.execute("""create table if not exists pregnancy_protocol(
        iid integer primary key, brand text, product text, lead integer, gap integer,
        history text default '', first_day text default '')""")

def config(c,iid=0):
    row=c.execute('select brand,product,lead,gap,history,first_day from pregnancy_protocol where iid in (0,?) order by iid desc limit 1',(iid,)).fetchone()
    return tuple(row) if row else DEFAULT+('','')

def settings(c):
    b,p,n,g=config(c)[:4]
    opts=''.join(f'<option value="{k}" {"selected" if b==k else ""}>{v}</option>' for k,v in NAMES.items())
    return f"""<div class="full"><h3>Gebelik aşısı protokolü</h3><label>Yeni gebelikler<select name="pv" onchange="document.getElementById('pvCustom').hidden=this.value!='custom'">{opts}</select></label>
    <div id="pvCustom" {'' if b=='custom' else 'hidden'}><label>Ürün adı<input name="pv_name" maxlength="60" value="{escape(p)}"></label>
    <label>İlk hatırlatma (doğuma kalan gün)<input type="number" name="pv_lead" value="{n}"></label>
    <label>İkinci hatırlatma (ilkinden kaç gün sonra, tek doz için 0)<input type="number" name="pv_gap" value="{g}"></label></div>
    <p class="mut">Değişiklik mevcut gebelikleri etkilemez. Mevcut planı Gebe kartındaki İşlemler menüsünden kontrol edin.</p></div>"""

def save(c,f,active):
    b=f['pv']
    if b not in NAMES:raise ValueError
    p,n,g='',42,0
    if b=='custom':
        p=f.get('pv_name','').strip()
        n,g=int(f.get('pv_lead','')),int(f.get('pv_gap',''))
        if not 0<len(p)<=60 or not 0<=g<n<=280:raise ValueError
    old=config(c)[:4]
    for r in active.values():
        c.execute('insert or ignore into pregnancy_protocol(iid,brand,product,lead,gap) values(?,?,?,?,?)',(r['id'],*old))
    c.execute('insert or replace into pregnancy_protocol(iid,brand,product,lead,gap) values(0,?,?,?,?)',(b,p,n,g))

def prior_entries(c,r):
    """Only completed vaccine records for this animal and pregnancy."""
    import re
    from text_search import normalize
    found=[]
    for row in c.execute("""select id,product,notes,applied_date from health
            where animal_id=? and kind='Aşı' and coalesce(notes,'') not like 'PV2|%'
            order by applied_date,id""",(r['animal_id'],)):
        notes=row['notes'] or ''
        token=re.match(r'GEBELIK_ASI[|](\d+)[|]([78])(?:\D|$)',notes)
        if token and int(token[1])!=r['id']:continue
        title=normalize(row['product'])
        if not token and not any(k in title for k in ('kolibin','rotavec','gebelik asi')):continue
        try:day=date.fromisoformat(row['applied_date'])
        except (TypeError,ValueError):
            if token:found.append(('other','',row['id'],row['product'] or ''))
            continue
        if not r['insemination_date']<=day.isoformat()<=date.today().isoformat():continue
        role='other'
        if re.fullmatch(r'kolibin rc neo( 1 doz| ilk doz)?',title):role='kol'
        elif re.fullmatch(r'kolibin rc neo (2 doz|rapel|tekrar dozu)',title):role='second'
        elif title=='7 ay gebelik asisi' or (token and token[2]=='7' and not title):role='seven'
        if token and token[2]=='8':role='other'
        found.append((role,day.isoformat(),row['id'],row['product'] or 'Gebelik aşısı'))
    return found


def match_entries(entries,r,hist):
    if not entries:return hist,''
    try:
        due=date.fromisoformat(r['due_date']) if r['due_date'] else date.fromisoformat(r['insemination_date'])+timedelta(days=280)
        day=date.fromisoformat(entries[0][1])
    except (ValueError,TypeError):return 'review',''
    if entries[0][0]!='kol' or hist=='repeat' or not 35<=(due-day).days<=49:
        return 'review',''
    if len(entries)==1:return 'first',day.isoformat()
    if len(entries)==2 and entries[1][0] in ('kol','second') and entries[1][1]==(day+timedelta(days=21)).isoformat():
        return 'complete',''
    return 'review',''


def legacy_pair(entries):
    from text_search import normalize
    if len(entries)!=2:return ''
    a,b=entries
    if a[0]!='seven' or normalize(b[3])!='8 ay gebelik asisi' or not a[1] or a[1]>=b[1]:return ''
    return f"pair:{a[2]}:{a[1]}:{b[2]}:{b[1]}"


def status(c,r):
    iid=r['id']
    b,p,n,g,hist,first=config(c,iid)
    aid=r['animal_id']
    token=f'PV2|{iid}|'
    rows=c.execute("select applied_date,notes from health where animal_id=? and notes like ?",(aid,token+'%')).fetchall()
    doses={x['notes'].split('|')[2]:x['applied_date'] for x in rows}
    if hist.startswith('pair:'):
        matched=b=='kol' and hist==legacy_pair(prior_entries(c,r))
        return b,p,n,g,'recorded' if matched else 'review','',doses
    manual=bool(hist)
    if not hist and b=='kol':
        prior=c.execute("""select i.id,h.notes from inseminations i join health h on h.animal_id=i.animal_id
          and h.notes like 'PV2|'||i.id||'|%' where i.animal_id=? and i.insemination_date<?
          and exists(select 1 from calves where mother_id=i.animal_id and birth_date between i.insemination_date and ?)""",(aid,r['insemination_date'],r['insemination_date']))
        codes={x['notes'] for x in prior}
        if any(x.endswith('|kol2') and x[:-1]+'1' in codes or x.endswith('|kolR') for x in codes):hist='repeat'
        for note in codes:
            if note.endswith('|kol2') and config(c,int(note.split('|')[1]))[4]=='first':hist='repeat'
    if b=='kol' and 'kol2' in doses:return b,p,n,g,'complete',first,doses
    if b=='kol' and not doses and hist=='first':
        extra=[x for x in prior_entries(c,r) if x[1]!=first]
        if extra:
            if len(extra)==1 and extra[0][0] in ('kol','second') and extra[0][1]==(date.fromisoformat(first)+timedelta(days=21)).isoformat():
                hist='complete'
            else:hist='review'
        return b,p,n,g,hist,first,doses
    if b=='kol' and not doses and hist not in ('complete','first'):
        entries=prior_entries(c,r)
        if entries and not (manual and all(x[0]=='seven' for x in entries)):
            hist,first=match_entries(entries,r,hist)
    elif b!='kol' and not manual and not doses and prior_entries(c,r):
        hist='review'
    return b,p,n,g,hist,first,doses

def task(c,r,due,today):
    b,p,n,g,hist,first,doses=status(c,r)
    if b=='off' or hist in ('complete','recorded'):return
    name=p or NAMES[b]
    delta=lambda days:due-timedelta(days=days)
    code=b+'1'
    start=end=target=delta(n)
    label='Tek doz'
    review=hist=='review' or b=='kol' and not hist
    if review:
        label='Aşı geçmişini doğrula'
        target=delta(49 if b=='kol' else 84 if b=='rot' else n)
    elif b=='kol' and hist=='repeat':
        code='kolR';label='Tekrar dozu'
        start,target,end=map(delta,(28,21,14))
    elif b=='rot':
        start,end=delta(84),delta(21)
    elif b=='kol' or g:
        label='1. doz'
        if b=='kol':start,end=delta(49),delta(35)
        applied=doses.get(code) or first
        if applied:
            label='2. doz';code=b+'2'
            target=date.fromisoformat(applied)+timedelta(days=21 if b=='kol' else g)
            start=end=target
            if not delta(28 if b=='kol' else 280)<=target<=delta(14 if b=='kol' else 1):review=True
    if code in doses:return
    if (review and label=='2. doz') or (not review and today>end):
        label='Aralık dışında · Veteriner değerlendirmesi';review=True;target=min(today,target)
    detail='Üreme → Gebe → İşlemler → Aşı planı' if review else ('Uygulama: '+start.strftime('%d/%m/%Y')+(' – '+end.strftime('%d/%m/%Y') if start!=end else ''))
    return dict(title=name+' · '+label,detail=detail,code='review' if review else code,
                ready=not review and start<=today<=end,task_date=target.isoformat(),end=end.isoformat())

def editor(c,r):
    b,p,n,g,hist,first,doses=status(c,r)
    if doses:return '<p>Aşı planı: '+escape(p or NAMES[b])+' · Uygulama kaydı var.</p>'
    entries=prior_entries(c,r) if b=='kol' else []
    notice=''
    if entries:
        listing=''.join('<li>'+escape(name)+' · '+(date.fromisoformat(day).strftime('%d/%m/%Y') if day else 'Tarihi kontrol edin')+'</li>' for _,day,_,name in entries)
        notice='<div><b>Bu gebelikte kayıtlı aşılar</b><ul>'+listing+'</ul></div>'
        pair=legacy_pair(entries)
        if pair and hist!='complete':
            interval=(date.fromisoformat(entries[1][1])-date.fromisoformat(entries[0][1])).days
            notice+=f'<p>İki uygulama arasında {interval} gün var.</p>'
            if interval!=21:
                notice+='<p style="color:#984500">Aralık 21 günden farklı. Serinin yeterliliğini veterinerle değerlendirin.</p>'
            if hist=='recorded':
                notice+='<p>İki kayıt Kolibin RC Neo olarak doğrulandı. Bu gebelikte yeni doz planlanmadı.</p>'
                action='<button class="btn alt">Ürün onayını geri al</button>'
                choice='undo'
            else:
                action='<button class="btn">İkisi de Kolibin RC Neo</button>'
                choice='recorded'
            return f"""<details style="min-width:0"><summary style="padding:12px 4px;cursor:pointer">Aşı planı · Kolibin RC Neo</summary>{notice}
            <form method="post" action="/pregnancy-vaccine/history">
            <input type="hidden" name="animal_id" value="{r['animal_id']}"><input type="hidden" name="insemination_id" value="{r['id']}">
            <input type="hidden" name="brand" value="kol"><input type="hidden" name="history" value="{choice}">
            <input type="hidden" name="pair" value="{pair}">{action}</form></details>"""
        if hist=='first' and first:
            notice+='<p>İlk doz tarihi alındı. 21 gün sonrası: '+(date.fromisoformat(first)+timedelta(days=21)).strftime('%d/%m/%Y')+'</p>'
        elif hist=='complete':notice+='<p>Aşılama tamamlandı.</p>'
        elif hist=='review':
            notice+='<p>Ürün ve doz geçmişini doğrulayın. Otomatik doz planlanmadı.</p>'
            if len(entries)==1 and entries[0][0]=='seven' and entries[0][1]:
                notice+=f"""<form method="post" action="/pregnancy-vaccine/history" onsubmit="return confirm('Bu kayıt Kolibin RC Neo ilk dozu mu?')">
                <input type="hidden" name="animal_id" value="{r['animal_id']}"><input type="hidden" name="insemination_id" value="{r['id']}">
                <input type="hidden" name="legacy_id" value="{entries[0][2]}"><input type="hidden" name="first_day" value="{entries[0][1]}">
                <input type="hidden" name="brand" value="kol"><input type="hidden" name="history" value="first">
                <button class="btn">Kolibin ilk dozu olarak onayla</button></form>"""
    options=''.join(f'<option value="{k}" {"selected" if k==b else ""}>{v}</option>' for k,v in NAMES.items() if k!='custom' or b=='custom')
    states={'':'Geçmiş bilinmiyor','initial':'İlk seri · Henüz uygulanmadı','repeat':'Kolibin · Önceki seri tamamlandı','first':'Bu gebelikte ilk doz yapıldı (iki dozlu plan)','complete':'Bu gebelikte aşılama tamamlandı'}
    fields=''.join(f'<option value="{k}" {"selected" if k==hist else ""}>{v}</option>' for k,v in states.items())
    return f"""<details style="min-width:0"><summary style="padding:12px 4px;cursor:pointer">Aşı planı · {escape(p or NAMES[b])}</summary>{notice}
    <form method="post" action="/pregnancy-vaccine/history" style="display:grid;grid-template-columns:minmax(0,1fr);gap:8px">
    <input type="hidden" name="insemination_id" value="{r['id']}"><input type="hidden" name="animal_id" value="{r['animal_id']}">
    <label>Bu gebelik<select style="width:100%" name="brand">{options}</select></label>
    <label>Aşı geçmişi<select style="width:100%" name="history" onchange="this.form.elements.first_day.parentElement.style.display=this.value==='first'?'block':'none';this.form.elements.first_day.disabled=this.value!=='first'">{fields}</select></label>
    <label style="display:{'block' if hist=='first' else 'none'}">İlk doz tarihi<input {'' if hist=='first' else 'disabled'} required style="width:100%;min-width:0;box-sizing:border-box" type="date" name="first_day" value="{first}" max="{date.today()}"></label>
    <button class="btn">Planı kaydet</button></form></details>"""

def history(c,r,f):
    b,p,n,g,_,_,doses=status(c,r)
    brand=f.get('brand');hist=f.get('history','');first=''
    if doses or brand not in NAMES or brand=='custom' and b!='custom':raise ValueError
    if hist in ('recorded','undo'):
        pair=legacy_pair(prior_entries(c,r))
        if b!='kol' or brand!='kol' or not pair or f.get('pair')!=pair:raise ValueError
        if hist=='undo' and config(c,r['id'])[4]!=pair:raise ValueError
        c.execute('insert or replace into pregnancy_protocol values(?,?,?,?,?,?,?)',
                  (r['id'],b,p,n,g,pair if hist=='recorded' else '',''))
        return
    if 'legacy_id' in f:
        entries=prior_entries(c,r)
        if (b!='kol' or brand!='kol' or hist!='first' or len(entries)!=1 or
            entries[0][:3]!=('seven',f.get('first_day'),int(f['legacy_id']))):raise ValueError
    if brand!='custom':p,n,g='',42,0
    if hist not in ('','initial','repeat','first','complete') or hist=='repeat' and brand!='kol':raise ValueError
    if hist=='first':
        first=f.get('first_day','')
        if not (brand=='kol' or g) or not date.fromisoformat(r['insemination_date'])<=date.fromisoformat(first)<=date.today():raise ValueError
    c.execute('insert or replace into pregnancy_protocol values(?,?,?,?,?,?,?)',(r['id'],brand,p,n,g,hist,first))
