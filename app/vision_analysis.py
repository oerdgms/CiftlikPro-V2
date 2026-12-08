"""Provider-neutral visual cattle analysis and calibration workspace.

The module deliberately keeps image estimates separate from scale weights.  A
real scale value may be recorded alongside a capture; only that verified value
is copied to the normal weight history.  This gives the farm a safe dataset for
future local models or external providers without presenting an untrained
estimate as a measurement.
"""
from __future__ import annotations

import base64
import csv
from datetime import date, datetime
import html
import hmac
import io
import json
import os
from pathlib import Path
import re
from urllib.parse import parse_qs, quote, urlsplit

import multi_farm


PROVIDERS = (
    'ÇiftlikPro Saha Kaydı',
    'Herd Scan',
    'Agroninja Beefie3D',
    'CattleWeight AI',
    '406 Bovine',
    'ÇIRAQ / ÇIRAQ Agro',
    'Diğer',
)

SCHEMA = '''
CREATE TABLE IF NOT EXISTS animal_vision_analyses(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_type TEXT NOT NULL,
    subject_id INTEGER NOT NULL,
    capture_date TEXT NOT NULL,
    side_photo TEXT,
    face_photo TEXT,
    provider TEXT NOT NULL,
    external_reference TEXT,
    estimated_weight REAL,
    actual_weight REAL,
    bcs REAL,
    confidence REAL,
    breed_guess TEXT,
    review_status TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL,
    created_by TEXT
);
CREATE INDEX IF NOT EXISTS ix_vision_subject
    ON animal_vision_analyses(subject_type,subject_id,capture_date DESC,id DESC);
CREATE INDEX IF NOT EXISTS ix_vision_provider
    ON animal_vision_analyses(provider,capture_date DESC,id DESC);
'''


STYLE = r'''
<style id="cp-vision-style">
.vision-hero{background:linear-gradient(135deg,#104f37,#27825a);color:#fff;border-radius:20px;padding:22px 24px;display:flex;justify-content:space-between;align-items:flex-start;gap:18px;margin-bottom:12px}.vision-hero h1{margin:0 0 6px}.vision-hero p{margin:0;color:#e1f0e7;max-width:760px}.vision-safe{background:#ffffff24;border:1px solid #ffffff42;border-radius:999px;padding:7px 11px;white-space:nowrap;font-weight:800}.vision-kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:9px;margin:10px 0}.vision-kpi{background:#fff;border:1px solid #dce8e0;border-radius:13px;padding:12px}.vision-kpi span{display:block;color:#6b7c72;font-size:12px}.vision-kpi b{display:block;font-size:21px;margin-top:3px}.vision-layout{display:grid;grid-template-columns:minmax(340px,.8fr) minmax(480px,1.2fr);gap:12px;align-items:start}.vision-form{position:sticky;top:68px}.vision-form .form{grid-template-columns:1fr 1fr}.vision-file{border:1px dashed #a9c7b3;background:#f6fbf8;border-radius:12px;padding:11px}.vision-file input{border:0!important;padding:7px 0!important}.vision-help{font-size:11px;color:#697c70;margin-top:4px}.vision-list{display:grid;gap:9px}.vision-record{display:grid;grid-template-columns:104px minmax(0,1fr) auto;gap:12px;border:1px solid #dfe9e2;border-radius:14px;background:#fff;padding:11px;align-items:start}.vision-thumb{width:104px;height:92px;border-radius:10px;object-fit:cover;background:#edf4ef;display:grid;place-items:center;font-size:30px}.vision-record h3{margin:0 0 4px;font-size:17px}.vision-meta{color:#6a7c71;font-size:12px}.vision-values{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.vision-value{background:#eef6f1;border-radius:8px;padding:6px 8px;font-size:12px}.vision-value b{display:block;font-size:14px;color:#143d29}.vision-status{display:inline-flex;padding:5px 8px;border-radius:999px;background:#e9f6ed;color:#176b3a;font-size:11px;font-weight:850}.vision-status.collect{background:#eef2f0;color:#627169}.vision-status.estimate{background:#fff3d9;color:#966000}.vision-status.verified{background:#e7f2ff;color:#1b63a5}.vision-calibration{overflow:auto}.vision-calibration table{min-width:620px}.vision-note{border-left:4px solid #2c8557;background:#f2f8f4;padding:11px 13px;border-radius:9px;margin:9px 0}.vision-profile{border-left:4px solid #258256}.vision-profile-photo{width:66px;height:58px;border-radius:9px;object-fit:cover;float:left;margin:0 10px 5px 0}.vision-delete{margin-top:8px}.vision-empty{padding:25px;text-align:center;color:#718078;border:1px dashed #cbdad1;border-radius:13px;background:#fbfdfc}
@media(max-width:1050px){.vision-kpis{grid-template-columns:repeat(3,1fr)}.vision-layout{grid-template-columns:1fr}.vision-form{position:static}}
@media(max-width:650px){.vision-hero{padding:15px;flex-direction:column;border-radius:14px}.vision-safe{white-space:normal}.vision-kpis{grid-template-columns:1fr 1fr}.vision-kpis .vision-kpi:last-child{grid-column:1/-1}.vision-form .form{grid-template-columns:1fr}.vision-record{grid-template-columns:76px minmax(0,1fr)}.vision-thumb{width:76px;height:72px}.vision-record>div:last-child{grid-column:1/-1}.vision-record h3{font-size:15px}}
</style>
'''


def ensure_schema(ns):
    with ns['db']() as connection:
        connection.executescript(SCHEMA)


def _number(value, label, low=None, high=None):
    raw = str(value or '').strip().replace(',', '.')
    if not raw:
        return None
    try:
        result = float(raw)
    except (TypeError, ValueError):
        raise ValueError(label+' sayısal olmalıdır.')
    if low is not None and result < low:
        raise ValueError(label+f' en az {low:g} olmalıdır.')
    if high is not None and result > high:
        raise ValueError(label+f' en fazla {high:g} olmalıdır.')
    return round(result, 3)


def _capture_date(value):
    raw = str(value or date.today().isoformat()).strip()[:10]
    try:
        parsed = date.fromisoformat(raw)
    except ValueError:
        raise ValueError('Çekim tarihi geçersiz.')
    if parsed > date.today():
        raise ValueError('Çekim tarihi gelecekte olamaz.')
    return raw


def _subject(connection, source, subject_id):
    if source == 'animal':
        row = connection.execute(
            "select id,tag,nickname,breed,paddock,gender,photo_url,status from animals where id=?",
            (subject_id,),
        ).fetchone()
    elif source == 'calf':
        row = connection.execute(
            "select id,tag,nickname,breed,paddock,gender,photo_url,status from calves where id=?",
            (subject_id,),
        ).fetchone()
    else:
        row = None
    return dict(row) if row else None


def subjects(connection):
    result = []
    for source, table in (('animal', 'animals'), ('calf', 'calves')):
        clause = "where coalesce(status,'Aktif')='Aktif'"
        if source == 'calf':
            clause += ' and promoted_animal_id is null'
        rows = connection.execute(
            f"select id,tag,nickname,breed,paddock,gender,photo_url from {table} {clause} order by tag"
        ).fetchall()
        result.extend(dict(row, source=source) for row in rows)
    return sorted(result, key=lambda item: str(item.get('tag') or ''))


def calibrations(connection):
    rows = connection.execute('''
        select provider,count(*) samples,
               avg(actual_weight-estimated_weight) bias,
               avg(abs(actual_weight-estimated_weight)) mae,
               avg(case when actual_weight>0 then
                   100.0*(1.0-abs(actual_weight-estimated_weight)/actual_weight) end) accuracy
        from animal_vision_analyses
        where estimated_weight>0 and actual_weight>0
        group by provider order by samples desc,provider
    ''').fetchall()
    return {row['provider']: dict(row) for row in rows}


def _corrected(record, calibration):
    estimated = record.get('estimated_weight')
    if estimated is None:
        return None
    if calibration and int(calibration.get('samples') or 0) >= 3:
        return round(float(estimated)+float(calibration.get('bias') or 0), 1)
    return round(float(estimated), 1)


def data_snapshot(connection, limit=100):
    subject_list = subjects(connection)
    subject_map = {(row['source'], row['id']): row for row in subject_list}
    all_rows = [dict(row) for row in connection.execute(
        'select * from animal_vision_analyses order by capture_date desc,id desc'
    ).fetchall()]
    calibration_map = calibrations(connection)
    face_counts = {
        (row['subject_type'], row['subject_id']): int(row['n'])
        for row in connection.execute('''select subject_type,subject_id,count(*) n
            from animal_vision_analyses where coalesce(face_photo,'')<>''
            group by subject_type,subject_id''').fetchall()
    }
    records = []
    for item in all_rows:
        subject = subject_map.get((item['subject_type'], item['subject_id']))
        if subject is None:
            subject = _subject(connection, item['subject_type'], item['subject_id']) or {
                'id': item['subject_id'], 'tag': 'Silinmiş kayıt', 'nickname': '',
                'source': item['subject_type'], 'paddock': '', 'breed': '', 'gender': ''
            }
            subject['source'] = item['subject_type']
        item['subject'] = subject
        item['face_count'] = face_counts.get((item['subject_type'], item['subject_id']), 0)
        item['side_photo_url'] = '/uploads/'+quote(item['side_photo']) if item.get('side_photo') else ''
        item['face_photo_url'] = '/uploads/'+quote(item['face_photo']) if item.get('face_photo') else ''
        item['calibrated_weight'] = _corrected(item, calibration_map.get(item['provider']))
        if item.get('actual_weight') and item.get('estimated_weight'):
            actual = float(item['actual_weight'])
            item['error_kg'] = round(float(item['estimated_weight'])-actual, 1)
            item['accuracy'] = round(max(0.0, 100.0*(1.0-abs(item['error_kg'])/actual)), 1)
        else:
            item['error_kg'] = item['accuracy'] = None
        records.append(item)

    latest = {}
    for item in records:
        latest.setdefault((item['subject_type'], item['subject_id']), item)
    latest_rows = list(latest.values())
    weights = [float(row['calibrated_weight']) for row in latest_rows if row.get('calibrated_weight')]
    scores = [float(row['bcs']) for row in latest_rows if row.get('bcs')]
    verified = sum(bool(row.get('estimated_weight') and row.get('actual_weight')) for row in records)
    summary = {
        'captures': len(records),
        'subjects': len(latest_rows),
        'verified': verified,
        'identity_ready': sum(count >= 3 for count in face_counts.values()),
        'total_weight': round(sum(weights), 1),
        'average_weight': round(sum(weights)/len(weights), 1) if weights else 0,
        'average_bcs': round(sum(scores)/len(scores), 2) if scores else 0,
        'daily_dm': round(sum(weights)*0.025, 1),
    }
    return {
        'subjects': subject_list,
        'records': records[:limit],
        'summary': summary,
        'calibrations': list(calibration_map.values()),
        'providers': list(PROVIDERS),
    }


def _uploads_path(ns):
    return Path(os.fspath(ns['UPLOADS']))


def _save_file(ns, prefix, upload):
    if not isinstance(upload, dict) or not upload.get('content'):
        return ''
    return ns['save_optimized_upload'](prefix, upload)


def _save_data_url(ns, prefix, raw):
    raw = str(raw or '')
    if not raw:
        return ''
    if ',' in raw:
        raw = raw.split(',', 1)[1]
    try:
        content = base64.b64decode(raw, validate=True)
    except Exception:
        raise ValueError('Fotoğraf okunamadı.')
    if not content or len(content) > 15*1024*1024:
        raise ValueError('Fotoğraf boş veya 15 MB sınırını aşıyor.')
    try:
        data = ns['optimized_webp_bytes'](content)
    except Exception:
        raise ValueError('Geçerli bir fotoğraf seçin.')
    folder = _uploads_path(ns)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.webp"
    (folder/name).write_bytes(data)
    return name


def _real_weight_on_date(connection, source, subject_id, capture_date):
    table, fk = ('weights', 'animal_id') if source == 'animal' else ('calf_weights', 'calf_id')
    row = connection.execute(
        f'select weight from {table} where {fk}=? and measure_date=? order by id desc limit 1',
        (subject_id, capture_date),
    ).fetchone()
    return float(row['weight']) if row else None


def save_record(ns, fields, username, side_upload=None, face_upload=None, json_images=False):
    source = str(fields.get('subject_type') or fields.get('source') or '').strip().lower()
    try:
        subject_id = int(fields.get('subject_id') or 0)
    except (TypeError, ValueError):
        raise ValueError('Hayvan seçimi geçersiz.')
    if source not in ('animal', 'calf') or subject_id < 1:
        raise ValueError('Hayvan seçin.')
    capture = _capture_date(fields.get('capture_date'))
    provider = str(fields.get('provider') or PROVIDERS[0]).strip()
    if provider not in PROVIDERS:
        provider = 'Diğer'
    estimated = _number(fields.get('estimated_weight'), 'Tahmini kilo', 1, 2000)
    supplied_actual = _number(fields.get('actual_weight'), 'Gerçek tartım', 1, 2000)
    bcs = _number(fields.get('bcs'), 'Vücut kondisyon puanı', 1, 5)
    confidence = _number(fields.get('confidence'), 'Güven oranı', 0, 100)
    notes = str(fields.get('notes') or '').strip()[:2000]
    breed_guess = str(fields.get('breed_guess') or '').strip()[:120]
    external_reference = str(fields.get('external_reference') or '').strip()[:200]

    side_name = face_name = ''
    try:
        if json_images:
            side_name = _save_data_url(ns, f'vision_side_{source}_{subject_id}', fields.get('side_data'))
            face_name = _save_data_url(ns, f'vision_face_{source}_{subject_id}', fields.get('face_data'))
        else:
            side_name = _save_file(ns, f'vision_side_{source}_{subject_id}', side_upload)
            face_name = _save_file(ns, f'vision_face_{source}_{subject_id}', face_upload)
        if not any((side_name, face_name, estimated, supplied_actual, bcs)):
            raise ValueError('En az bir fotoğraf, kilo veya kondisyon değeri girin.')
        with ns['db']() as connection:
            subject = _subject(connection, source, subject_id)
            if not subject:
                raise ValueError('Hayvan bulunamadı.')
            existing_actual = _real_weight_on_date(connection, source, subject_id, capture)
            if supplied_actual is not None and existing_actual is not None and abs(supplied_actual-existing_actual) > .05:
                raise ValueError(
                    f'Bu tarihte {existing_actual:g} kg tartım zaten var. Doğrulama kilosunu aynı girin veya tarihi değiştirin.'
                )
            actual = existing_actual if existing_actual is not None else supplied_actual
            if estimated is not None and actual is not None:
                review = 'Tartımla doğrulandı'
            elif actual is not None:
                review = 'Referans tartım'
            elif estimated is not None:
                review = 'Tahmini'
            else:
                review = 'Veri toplama'
            record_id = connection.execute('''insert into animal_vision_analyses(
                subject_type,subject_id,capture_date,side_photo,face_photo,provider,
                external_reference,estimated_weight,actual_weight,bcs,confidence,
                breed_guess,review_status,notes,created_at,created_by)
                values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', (
                source, subject_id, capture, side_name, face_name, provider,
                external_reference, estimated, actual, bcs, confidence,
                breed_guess, review, notes,
                datetime.now().strftime('%Y-%m-%d %H:%M:%S'), username,
            )).lastrowid
            if supplied_actual is not None and existing_actual is None:
                table, fk = ('weights', 'animal_id') if source == 'animal' else ('calf_weights', 'calf_id')
                connection.execute(
                    f'insert into {table}({fk},measure_date,weight,notes) values(?,?,?,?)',
                    (subject_id, capture, supplied_actual, 'Görüntülü analiz doğrulama tartımı · '+provider),
                )
        return record_id, subject, review
    except Exception:
        for name in (side_name, face_name):
            if name:
                try:
                    (_uploads_path(ns)/name).unlink()
                except OSError:
                    pass
        raise


def delete_record(ns, record_id):
    with ns['db']() as connection:
        row = connection.execute('select * from animal_vision_analyses where id=?', (record_id,)).fetchone()
        if not row:
            return None
        connection.execute('delete from animal_vision_analyses where id=?', (record_id,))
    for key in ('side_photo', 'face_photo'):
        if row[key]:
            try:
                (_uploads_path(ns)/row[key]).unlink()
            except OSError:
                pass
    return dict(row)


def _moneyless(value, suffix=''):
    if value is None:
        return '—'
    return f'{float(value):,.1f}'.replace(',', 'X').replace('.', ',').replace('X', '.')+suffix


def _status_class(value):
    if value == 'Tartımla doğrulandı':
        return 'verified'
    if value == 'Tahmini':
        return 'estimate'
    return 'collect'


def _record_card(item, csrf):
    esc = html.escape
    subject = item['subject']
    href = ('/animal?id=' if item['subject_type'] == 'animal' else '/calf?id=')+str(item['subject_id'])
    photo = (
        f'<img class="vision-thumb" src="{esc(item["side_photo_url"], quote=True)}" alt="Yan görünüm">'
        if item.get('side_photo_url') else '<div class="vision-thumb">🐄</div>'
    )
    values = []
    if item.get('estimated_weight') is not None:
        label = 'Kalibre' if item.get('calibrated_weight') != round(float(item['estimated_weight']), 1) else 'Tahmin'
        values.append(f'<span class="vision-value">{label}<b>{_moneyless(item["calibrated_weight"], " kg")}</b></span>')
    if item.get('actual_weight') is not None:
        values.append(f'<span class="vision-value">Gerçek tartım<b>{_moneyless(item["actual_weight"], " kg")}</b></span>')
    if item.get('bcs') is not None:
        values.append(f'<span class="vision-value">BCS<b>{_moneyless(item["bcs"], " / 5")}</b></span>')
    if item.get('accuracy') is not None:
        values.append(f'<span class="vision-value">Doğruluk<b>%{_moneyless(item["accuracy"])}</b></span>')
    values.append(f'<span class="vision-value">Yüz referansı<b>{item["face_count"]}/3</b></span>')
    delete_form = f'''<form class="vision-delete" method="post" action="/vision-analysis/delete" onsubmit="return confirm('Bu görüntülü analiz kaydı silinsin mi? Gerçek tartım geçmişi korunur.')"><input type="hidden" name="csrf" value="{esc(csrf, quote=True)}"><input type="hidden" name="id" value="{item['id']}"><button class="btn red compact-btn">Sil</button></form>'''
    return f'''<article class="vision-record">{photo}<div><h3><a class="taglink" href="{href}">{esc(str(subject.get('tag') or 'Hayvan'))}</a> {('· '+esc(str(subject.get('nickname')))) if subject.get('nickname') else ''}</h3><div class="vision-meta">{esc(str(item['capture_date']))} · {esc(str(item['provider']))} · {esc(str(subject.get('paddock') or 'Padoksuz'))}</div><div class="vision-values">{''.join(values)}</div>{('<p class="vision-meta">'+esc(str(item['notes']))+'</p>') if item.get('notes') else ''}</div><div><span class="vision-status {_status_class(item['review_status'])}">{esc(item['review_status'])}</span>{delete_form}</div></article>'''


def desktop_markup(ns, handler, query, message=''):
    ensure_schema(ns)
    with ns['db']() as connection:
        snapshot = data_snapshot(connection, 120)
    esc = html.escape
    token = multi_farm.csrf_token(handler)
    selected = str(query.get('subject', [''])[0])
    options = []
    for row in snapshot['subjects']:
        value = f"{row['source']}:{row['id']}"
        label = f"{row['tag']} · {row.get('nickname') or row.get('breed') or ('Buzağı' if row['source']=='calf' else 'Hayvan')}"
        options.append(f'<option value="{value}" {"selected" if value==selected else ""}>{esc(label)}</option>')
    provider_options = ''.join(f'<option>{esc(name)}</option>' for name in PROVIDERS)
    s = snapshot['summary']
    cards = ''.join(_record_card(item, token) for item in snapshot['records']) or '<div class="vision-empty">Henüz görüntülü analiz kaydı yok. İlk yan veya yüz fotoğrafını ekleyerek veri setini başlatın.</div>'
    calibration_rows = []
    for row in snapshot['calibrations']:
        ready = int(row['samples']) >= 3
        calibration_rows.append(f'''<tr><td>{esc(row['provider'])}</td><td>{row['samples']}</td><td>{_moneyless(row['bias'],' kg')}</td><td>{_moneyless(row['mae'],' kg')}</td><td>{('%'+_moneyless(row['accuracy'])) if row['accuracy'] is not None else '—'}</td><td><span class="vision-status {'verified' if ready else 'collect'}">{'Aktif' if ready else '3 doğrulama gerekli'}</span></td></tr>''')
    calibration_table = ''.join(calibration_rows) or '<tr><td colspan="6">Kalibrasyon için tahminle aynı güne ait en az üç gerçek tartım gerekir.</td></tr>'
    flash = f'<div class="flash">{esc(message)}</div>' if message else ''
    today = date.today().isoformat()
    return f'''{flash}<header class="vision-hero"><div><h1>📷 Görüntülü Hayvan Analizi</h1><p>Herd Scan tarzı kilo–kondisyon takibi ile 406 Bovine tarzı kimlik referanslarını aynı hayvan kartında toplar. Sonuçlar gerçek tartımla doğrulanana kadar tahmin olarak kalır.</p></div><span class="vision-safe">🛡 Saha doğrulamalı</span></header>
    <section class="vision-kpis"><div class="vision-kpi"><span>Görüntü kaydı</span><b>{s['captures']}</b></div><div class="vision-kpi"><span>İzlenen hayvan</span><b>{s['subjects']}</b></div><div class="vision-kpi"><span>Tartımla doğrulanan</span><b>{s['verified']}</b></div><div class="vision-kpi"><span>Kimlik veri seti hazır</span><b>{s['identity_ready']}</b></div><div class="vision-kpi"><span>Son tahmini toplam</span><b>{_moneyless(s['total_weight'],' kg')}</b><small>Günlük KM ≈ {_moneyless(s['daily_dm'],' kg')}</small></div></section>
    <div class="vision-note"><b>Nasıl kullanılır?</b> Hayvanı seçin, mümkünse tam yandan bir fotoğraf ve yüz referansı ekleyin. Başka bir uygulamanın tahmini varsa kaynağıyla girin. Aynı gün gerçek tartımı da girerseniz ÇiftlikPro sapmayı ölçer; üç doğrulamadan sonra o kaynağa işletmenize özel düzeltme uygular.</div>
    <div class="vision-layout"><section class="card vision-form"><h2>Yeni Görüntü / Sonuç</h2><form method="post" action="/vision-analysis/save" enctype="multipart/form-data" class="form" data-submit-lock="1" data-submit-text="⏳ Kaydediliyor…"><input type="hidden" name="csrf" value="{esc(token, quote=True)}"><label class="full">Hayvan<select name="subject" required><option value="">Hayvan seçin…</option>{''.join(options)}</select></label><label>Çekim Tarihi<input type="date" name="capture_date" value="{today}" required></label><label>Sonuç Kaynağı<select name="provider">{provider_options}</select></label><label class="vision-file">Yan Fotoğraf<input type="file" name="side_photo" accept="image/*"><span class="vision-help">Telefon seçim menüsünden kamera veya galeriyi kullanın. Yandan, tüm gövde görünür olsun.</span></label><label class="vision-file">Yüz / Baş Referansı<input type="file" name="face_photo" accept="image/*"><span class="vision-help">Otomatik kimlik modeli için aynı hayvandan farklı günlerde 3 referans hedefleyin.</span></label><label>Tahmini Canlı Ağırlık (kg)<input type="number" name="estimated_weight" min="1" max="2000" step="0.1" inputmode="decimal" placeholder="Uygulama / model sonucu"></label><label>Gerçek Tartım (kg)<input type="number" name="actual_weight" min="1" max="2000" step="0.1" inputmode="decimal" placeholder="Varsa kantar değeri"></label><label>Vücut Kondisyonu (1–5)<input type="number" name="bcs" min="1" max="5" step="0.25" inputmode="decimal" placeholder="Örn. 3,25"></label><label>Güven Oranı (%)<input type="number" name="confidence" min="0" max="100" step="0.1" inputmode="decimal"></label><label>Tahmini Irk<input name="breed_guess" maxlength="120"></label><label>Dış Kayıt / İş No<input name="external_reference" maxlength="200"></label><label class="full">Not<textarea name="notes" rows="3" placeholder="Çekim mesafesi, zemin, cihaz veya gözlem"></textarea></label><div class="full"><button class="btn">📷 Analiz Kaydını Ekle</button></div></form></section>
    <section><div class="filter-title"><div><h2>Son Kayıtlar</h2><p class="mut">Fotoğraf tahminleri ve tartım doğrulamaları</p></div><a class="btn alt" href="/vision-analysis/export.csv">CSV Dışa Aktar</a></div><div class="vision-list">{cards}</div></section></div>
    <section class="card vision-calibration" style="margin-top:12px"><h2>İşletme Kalibrasyonu</h2><p class="mut">Sapma = gerçek tartım − ham tahmin. En az üç doğrulamada düzeltme etkinleşir; gerçek tartım geçmişi her zaman ayrı tutulur.</p><table><thead><tr><th>Kaynak</th><th>Doğrulama</th><th>Ortalama Düzeltme</th><th>Ort. Mutlak Hata</th><th>Ort. Doğruluk</th><th>Durum</th></tr></thead><tbody>{calibration_table}</tbody></table></section>'''


def profile_markup(ns, source, subject_id):
    try:
        ensure_schema(ns)
        with ns['db']() as connection:
            row = connection.execute('''select * from animal_vision_analyses
                where subject_type=? and subject_id=?
                order by capture_date desc,id desc limit 1''', (source, subject_id)).fetchone()
            if row:
                latest = dict(row)
                latest['face_count'] = connection.execute('''select count(*) from animal_vision_analyses
                    where subject_type=? and subject_id=? and coalesce(face_photo,'')<>''',
                    (source, subject_id)).fetchone()[0]
                latest['side_photo_url'] = '/uploads/'+quote(latest['side_photo']) if latest.get('side_photo') else ''
                latest['calibrated_weight'] = _corrected(latest, calibrations(connection).get(latest['provider']))
            else:
                latest = None
    except Exception:
        latest = None
    href = f'/vision-analysis?subject={source}:{subject_id}'
    if not latest:
        return f'''<div class="card panel-card vision-profile"><h2>📷 Görüntülü Analiz</h2><p class="mut">Fotoğrafla kilo, kondisyon ve kimlik referansı henüz yok.</p><a class="btn alt" href="{href}">İlk Kaydı Ekle</a></div>'''
    image = f'<img class="vision-profile-photo" src="{html.escape(latest["side_photo_url"], quote=True)}" alt="Görüntülü analiz">' if latest.get('side_photo_url') else ''
    weight = _moneyless(latest.get('calibrated_weight'), ' kg')
    bcs = _moneyless(latest.get('bcs'), ' / 5')
    return f'''<div class="card panel-card vision-profile">{image}<h2>📷 Görüntülü Analiz</h2><div class="quick-metrics"><span class="pill">Son Tahmin<br><b>{weight}</b></span><span class="pill">BCS<br><b>{bcs}</b></span><span class="pill">Yüz Referansı<br><b>{latest['face_count']}/3</b></span></div><p class="mut">{html.escape(latest['provider'])} · {html.escape(latest['capture_date'])} · {html.escape(latest['review_status'])}</p><a class="btn alt" href="{href}">Analizi Aç / Yeni Kayıt</a></div>'''


def _inject_navigation(document, path):
    if 'href="/vision-analysis"' not in document:
        active = 'on' if path == '/vision-analysis' else ''
        document = document.replace(
            'Besi Performansı</a>',
            f'Besi Performansı</a><a class="{active}" href="/vision-analysis">📷 Görüntülü Analiz</a>',
            1,
        )
    return document


def _inject_profile(ns, document, path):
    if path == '/animals' and 'animal-profile-head' in document:
        match = re.search(r'name=["\']animal_id["\'] value=["\'](\d+)', document)
        if match:
            subject_id = int(match.group(1))
            link = f'<a class="btn alt" href="/vision-analysis?subject=animal:{subject_id}">📷 Görüntülü Analiz</a>'
            document = document.replace('<div class="animal-quick-actions">', '<div class="animal-quick-actions">'+link, 1)
            marker = '<section class="animal-card-panel" data-animal-panel="growth"><div class="panel-grid">'
            document = document.replace(marker, marker+profile_markup(ns, 'animal', subject_id), 1)
    elif path == '/calves' and '<div class="card profile">' in document:
        match = re.search(r'name=["\']calf_id["\'] value=["\'](\d+)', document)
        if match:
            subject_id = int(match.group(1))
            link = f'<a class="btn alt" href="/vision-analysis?subject=calf:{subject_id}">📷 Görüntülü Analiz</a>'
            document = document.replace('<div class="actions">', '<div class="actions">'+link, 1)
            marker = '<div class="grid calf-entry-grid" style="margin-top:14px">'
            document = document.replace(marker, profile_markup(ns, 'calf', subject_id)+marker, 1)
    return document


MOBILE_FUNCTIONS = r'''
function visionReadFile(file){return new Promise((resolve,reject)=>{if(!file){resolve('');return}if(file.size>15*1024*1024){reject(Error('Fotoğraf 15 MB sınırını aşıyor.'));return}let r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=()=>reject(Error('Fotoğraf okunamadı.'));r.readAsDataURL(file)})}
async function visionCenter(){nav('modules');topNow();el('view').innerHTML='<div class="card">Görüntülü analiz yükleniyor…</div>';try{let j=await api('/vision');cache.vision=j;let s=j.summary||{},today=new Date().toISOString().slice(0,10),opts=(j.subjects||[]).map(a=>`<option value="${a.source}:${a.id}">${esc(a.tag)}${a.nickname?' · '+esc(a.nickname):a.breed?' · '+esc(a.breed):''}</option>`).join(''),providers=(j.providers||[]).map(x=>`<option>${esc(x)}</option>`).join(''),rows=(j.records||[]).slice(0,20).map(x=>`<div class="item"><div class="row">${x.side_photo_url?`<img class="animal-thumb" src="${esc(x.side_photo_url)}">`:'<span class="animal-thumb animal-thumb-empty">📷</span>'}<div class="grow"><div class="tag">${esc(x.subject?.tag||'Hayvan')} · ${x.calibrated_weight?Number(x.calibrated_weight).toLocaleString('tr-TR')+' kg':'Kilo yok'}</div><div class="mut">${fd(x.capture_date)} · ${esc(x.provider)} · ${esc(x.review_status)}</div><div class="mut">BCS ${x.bcs||'—'} · Yüz ${x.face_count||0}/3</div></div></div></div>`).join('');el('view').innerHTML=`<button class="back" onclick="show('modules')">‹ Modüller</button><div class="card hero" style="margin-top:10px"><h2 style="margin:0 0 5px">📷 Görüntülü Hayvan Analizi</h2><div class="mut">Kilo, kondisyon ve kimlik referansını gerçek tartımla kalibre edin.</div></div><div class="grid"><div class="card metric"><b>${s.captures||0}</b><span class="mut">Kayıt</span></div><div class="card metric"><b>${s.verified||0}</b><span class="mut">Doğrulanan</span></div><div class="card metric"><b>${s.identity_ready||0}</b><span class="mut">Kimliğe Hazır</span></div><div class="card metric"><b>${Number(s.daily_dm||0).toLocaleString('tr-TR')} kg</b><span class="mut">Tahmini Günlük KM</span></div></div><div class="card"><div class="section-title"><h2>Yeni kayıt</h2><span class="pill">Tahmin ≠ tartım</span></div><select class="field" id="vsSubject"><option value="">Hayvan seçin…</option>${opts}</select><input class="field" type="date" id="vsDate" value="${today}"><select class="field" id="vsProvider">${providers}</select><label class="mut">Yan fotoğraf · kamera veya galeriden seç</label><input class="field" type="file" accept="image/*" id="vsSide"><label class="mut">Yüz / baş referansı</label><input class="field" type="file" accept="image/*" id="vsFace"><div class="form-grid"><input class="field" type="number" min="1" max="2000" step="0.1" id="vsEstimate" placeholder="Tahmini kg"><input class="field" type="number" min="1" max="2000" step="0.1" id="vsActual" placeholder="Gerçek tartım kg"><input class="field" type="number" min="1" max="5" step="0.25" id="vsBcs" placeholder="BCS 1–5"><input class="field" type="number" min="0" max="100" step="0.1" id="vsConfidence" placeholder="Güven %"></div><input class="field" id="vsBreed" placeholder="Tahmini ırk"><input class="field" id="vsRef" placeholder="Dış kayıt / iş no"><textarea class="field" id="vsNotes" placeholder="Çekim ve gözlem notu"></textarea><button class="btn full" id="vsSave" onclick="saveVisionMobile()">📷 Analiz Kaydını Ekle</button><div class="mut" style="margin-top:8px">Otomatik tanıma modeli henüz sonuç üretmez. Yüz fotoğrafları doğrulanmış kimlik veri setini oluşturur; gerçek tartım girilirse yalnız o değer kilo geçmişine eklenir.</div></div><div class="card"><div class="section-title"><h2>Son kayıtlar</h2><span class="pill">${(j.records||[]).length}</span></div>${rows||'<div class="empty">Henüz kayıt yok.</div>'}</div>`;topSoon()}catch(e){el('view').innerHTML='<div class="err">'+esc(e.message)+'</div>'}}
async function saveVisionMobile(){let selected=(el('vsSubject').value||'').split(':'),b=el('vsSave');if(selected.length!==2){alert('Hayvan seçin.');return}b.disabled=true;b.textContent='Fotoğraflar hazırlanıyor…';try{let images=await Promise.all([visionReadFile(el('vsSide').files[0]),visionReadFile(el('vsFace').files[0])]),body={subject_type:selected[0],subject_id:Number(selected[1]),capture_date:el('vsDate').value,provider:el('vsProvider').value,side_data:images[0],face_data:images[1],estimated_weight:el('vsEstimate').value,actual_weight:el('vsActual').value,bcs:el('vsBcs').value,confidence:el('vsConfidence').value,breed_guess:el('vsBreed').value,external_reference:el('vsRef').value,notes:el('vsNotes').value};b.textContent='Kaydediliyor…';let j=await api('/vision',{method:'POST',body:JSON.stringify(body)});alert(j.message);visionCenter()}catch(e){alert(e.message);b.disabled=false;b.textContent='📷 Analiz Kaydını Ekle'}}
'''


def enhance_mobile(document):
    if 'onclick="visionCenter()"' not in document:
        document = document.replace(
            '<div class="module-mobile-grid"><button class="module-mobile-card" onclick="mobileModule(\'finance\')">',
            '<div class="module-mobile-grid"><button class="module-mobile-card" onclick="visionCenter()"><b>📷 Görüntülü Analiz</b><span>Kilo, kondisyon ve kimlik referansı</span></button><button class="module-mobile-card" onclick="mobileModule(\'finance\')">',
            1,
        )
    if 'function visionCenter()' not in document:
        document = document.replace('function modulesHub()', MOBILE_FUNCTIONS+'\nfunction modulesHub()', 1)
    return document


def export_csv(ns, handler):
    with ns['db']() as connection:
        snapshot = data_snapshot(connection, 100000)
    out = io.StringIO()
    writer = csv.writer(out, delimiter=';')
    writer.writerow(['Kayıt','Tür','Küpe','Tarih','Kaynak','Ham Tahmin kg','Kalibre kg','Gerçek Tartım kg','BCS','Güven %','Hata kg','Doğruluk %','Yüz Referansı','Irk Tahmini','Dış Referans','Not'])
    for item in snapshot['records']:
        writer.writerow([
            item['id'], item['subject_type'], item['subject'].get('tag'), item['capture_date'],
            item['provider'], item.get('estimated_weight'), item.get('calibrated_weight'),
            item.get('actual_weight'), item.get('bcs'), item.get('confidence'),
            item.get('error_kg'), item.get('accuracy'), item.get('face_count'),
            item.get('breed_guess'), item.get('external_reference'), item.get('notes'),
        ])
    data = ('\ufeff'+out.getvalue()).encode('utf-8')
    handler.send_response(200)
    handler.send_header('Content-Type', 'text/csv; charset=utf-8')
    handler.send_header('Content-Disposition', 'attachment; filename="gorsel_hayvan_analizi.csv"')
    handler.send_header('Content-Length', str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


def _api_allowed(ns, handler):
    ok, _, message = ns['license_status']()
    if not ok:
        handler.send_json({'ok': False, 'error': 'license_required', 'message': message}, 403)
        return None
    return handler.api_require()


def install(ns):
    old_init = ns['init_db']
    def init_db():
        old_init()
        ensure_schema(ns)
    ns['init_db'] = init_db

    old_page = ns['page']
    def page(title, body, path='/', user='admin', flash=''):
        document = old_page(title, body, path, user, flash)
        document = _inject_navigation(document, path)
        document = _inject_profile(ns, document, path)
        if 'cp-vision-style' not in document:
            document = document.replace('</head>', STYLE+'</head>', 1)
        return document
    ns['page'] = page

    app = ns['App']
    old_mobile = app.mobile_app_html
    def mobile_app_html(self):
        return enhance_mobile(old_mobile(self))
    app.mobile_app_html = mobile_app_html

    old_get = app.do_GET
    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path
        if path == '/api/v1/vision':
            user = _api_allowed(ns, self)
            if not user:
                return
            ensure_schema(ns)
            with ns['db']() as connection:
                payload = data_snapshot(connection, 100)
            payload.update({'ok': True})
            return self.send_json(payload)
        if path not in ('/vision-analysis', '/vision-analysis/export.csv'):
            return old_get(self)
        if not self.require():
            return
        ensure_schema(ns)
        if path.endswith('.csv'):
            return export_csv(ns, self)
        query = parse_qs(url.query)
        message = query.get('msg', [''])[0]
        body = desktop_markup(ns, self, query, message)
        username = self.user()['username']
        return self.send_html(ns['page']('Görüntülü Hayvan Analizi', body, '/vision-analysis', username, ''))
    app.do_GET = do_GET

    old_post = app.do_POST
    def do_POST(self):
        path = urlsplit(self.path).path
        if path == '/api/v1/vision':
            user = _api_allowed(ns, self)
            if not user:
                return
            body = self.json_body()
            if body is None:
                return self.send_json({'ok': False, 'error': 'invalid_json', 'message': 'Kayıt okunamadı.'}, 400)
            try:
                record_id, subject, review = save_record(ns, body, user['username'], json_images=True)
            except ValueError as exc:
                return self.send_json({'ok': False, 'error': 'bad_request', 'message': str(exc)}, 400)
            ns['audit'](user['username'], 'Görüntülü analiz kaydı', f"{subject['tag']} · {review} · #{record_id}", self.client_ip())
            return self.send_json({'ok': True, 'id': record_id, 'message': 'Görüntülü analiz kaydedildi.'})
        if path not in ('/vision-analysis/save', '/vision-analysis/delete'):
            return old_post(self)
        if not self.require():
            return
        fields = self.post_data()
        token = multi_farm.csrf_token(self)
        submitted = str(fields.get('csrf') or '')
        if not token or not hmac.compare_digest(token.encode(), submitted.encode()):
            return self.send_html('Oturum doğrulanamadı. Görüntülü analiz ekranını yeniden açın.', 403)
        username = self.user()['username']
        if path.endswith('/delete'):
            try:
                record_id = int(fields.get('id') or 0)
            except (TypeError, ValueError):
                record_id = 0
            deleted = delete_record(ns, record_id)
            if deleted:
                ns['audit'](username, 'Görüntülü analiz kaydı silindi', f'#{record_id}', self.client_ip())
            return self.redirect('/vision-analysis', 'Kayıt silindi.' if deleted else 'Kayıt bulunamadı.')
        raw_subject = str(fields.get('subject') or '')
        try:
            source, subject_id = raw_subject.split(':', 1)
            fields['subject_type'] = source
            fields['subject_id'] = int(subject_id)
            record_id, subject, review = save_record(
                ns, fields, username,
                side_upload=fields.get('side_photo'), face_upload=fields.get('face_photo'),
            )
        except (ValueError, OSError) as exc:
            return self.redirect('/vision-analysis', str(exc))
        ns['audit'](username, 'Görüntülü analiz kaydı', f"{subject['tag']} · {review} · #{record_id}", self.client_ip())
        return self.redirect('/vision-analysis', 'Görüntülü analiz kaydedildi: '+subject['tag']+' · '+review+'.')
    app.do_POST = do_POST

