"""Local first-run enrollment for the primary enterprise."""
from contextlib import closing
from html import escape
import re
import secrets
from urllib.parse import urlsplit

PROFILE = ('farm_name', 'owner_name', 'business_no', 'province', 'district', 'phone', 'email', 'address')
PUBLIC = {'/api/v1/status', '/app-build.json', '/app-manifest.json', '/app-service-worker.js'}


def page(token, values, message):
    def field(key, title, kind='text', required=False, auto='off'):
        value = '' if kind == 'password' else escape(values.get(key, ''))
        attrs = 'required' if required else ''
        return f'<label>{title}{" *" if required else ""}<input name="{key}" type="{kind}" value="{value}" autocomplete="{auto}" maxlength="200" {attrs}></label>'

    return f"""<!doctype html><html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>İlk kurulum · ÇiftlikPro</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#eff6f2;color:#17392d;font:16px system-ui}}
main{{max-width:680px;margin:24px auto;padding:24px;background:white;border-radius:20px}}
h1{{font-size:26px;margin:6px 0}}h2{{font-size:18px;margin:20px 0 12px}}
p{{color:#53695e;margin:6px 0}}strong{{color:#087459}}[role=alert]{{color:#a52525}}
section{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
label{{font-size:14px;font-weight:600;min-width:0}}
input,button{{width:100%;padding:11px;font:16px system-ui;border:1px solid #bfd4ca;border-radius:10px;margin-top:5px}}
button{{background:#087459;color:white;font-weight:bold;margin-top:20px;cursor:pointer}}
@media(max-width:540px){{section{{grid-template-columns:1fr}}main{{margin:0;padding:18px}}}}
</style><main><strong>ÇiftlikPro</strong><h1>İlk kurulum</h1>
<p>İşletmenizi ve ilk yönetici hesabınızı oluşturun. * Zorunlu alan</p>
<p role="alert">{escape(message)}</p>
<form action="/first-setup" method="post"><input type="hidden" name="token" value="{token}">
<h2>İşletme bilgileri</h2><section>
{field('farm_name','İşletme adı',required=True)}{field('business_no','İşletme numarası')}
{field('owner_name','İşletme sahibi')}{field('phone','Telefon','tel')}
{field('province','İl')}{field('district','İlçe')}
{field('address','Adres')}{field('email','İşletme e-postası','email')}</section>
<h2>Yönetici hesabı</h2><section>
{field('full_name','Ad soyad',required=True,auto='name')}{field('username','Kullanıcı adı',required=True,auto='username')}
{field('password','Şifre (en az 8 karakter)','password',True,'new-password')}
{field('confirm','Şifre tekrarı','password',True,'new-password')}
{field('recovery_email','Şifre kurtarma e-postası','email')}</section>
<button>Kurulumu tamamla</button></form></main></html>"""


def install(app, db, password_hash):
    with closing(db()) as c:
        if c.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            return
    token = secrets.token_urlsafe(32)
    get, post = app.do_GET, app.do_POST

    def handle(self):
        path = urlsplit(self.path).path
        if self.command == 'GET' and (path in PUBLIC or path.startswith('/app-assets/')):
            return get(self)
        headers = [('Cache-Control','no-store'), ('X-Frame-Options','DENY')]
        if self.client_address[0] not in ('127.0.0.1','::1') or not re.fullmatch(
                r'(127\.0\.0\.1|localhost|\[::1\])(:[0-9]+)?', self.headers.get('Host','').lower()):
            return self.send_html('ÇiftlikPro ilk kurulumunu sunucu bilgisayarında tamamlayın.',403,headers)
        if self.command == 'GET':
            return self.send_html(page(token, {}, ''),200,headers)
        size = self.headers.get('Content-Length','')
        if path != '/first-setup' or not re.fullmatch('[0-9]{1,5}',size) or int(size)>32000:
            return self.send_html('Geçersiz kurulum isteği.',400,headers)
        f = self.form()
        if not secrets.compare_digest(f.get('token','').encode(),token.encode()):
            return self.send_html('Kurulum sayfasını yenileyin.',403,headers)
        data = {k:f.get(k,'').strip() for k in (*PROFILE,'full_name','username','recovery_email')}
        pw = f.get('password','')
        error = ''
        if not all(data[k] for k in ('farm_name','full_name','username')):
            error = 'İşletme adı, ad soyad ve kullanıcı adı zorunludur.'
        elif any(len(v)>200 for v in data.values()) or not re.fullmatch(r'[\w.@+-]{1,64}',data['username']):
            error = 'Kullanıcı adında boşluk kullanmayın ve alan uzunluklarını kontrol edin.'
        elif any(data[k] and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',data[k]) for k in ('email','recovery_email')):
            error = 'E-posta adresini kontrol edin.'
        elif not 8 <= len(pw.strip()) <= 200 or pw != f.get('confirm'):
            error = 'Şifre en az 8 karakter olmalı ve iki alanda aynı olmalıdır.'
        if error:
            return self.send_html(page(token,data,error),400,headers)
        digest = password_hash(pw)
        with closing(db()) as c, c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM users LIMIT 1').fetchone():
                return self.send_html('Kurulum zaten tamamlandı.',409,headers)
            c.executemany('INSERT OR REPLACE INTO settings(setting_key,setting_value) VALUES(?,?)',
                          [(k,data[k]) for k in PROFILE if data[k]])
            c.execute("""INSERT INTO users(username,password,role,full_name,active,recovery_email,password_changed_at)
                         VALUES(?,?,'admin',?,1,?,datetime('now','localtime'))""",
                      (data['username'],digest,data['full_name'],data['recovery_email']))
        app.do_GET, app.do_POST = get, post
        return self.redirect('/login','Kurulum tamamlandı. Yönetici hesabınızla giriş yapın.')

    app.do_GET = app.do_POST = handle
