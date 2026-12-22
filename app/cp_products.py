CP_PRODUCTS = [["5730 · Premium Süt 19 Yemi","https://www.cpyem.com.tr/premium-sut19",None],
["5740 · Premium Süt 21 Yemi","https://www.cpyem.com.tr/premium-sut21",None],
["0790 · Premium S Süt 19 Yemi","https://www.cpyem.com.tr/premium-s-sut19",None],
["0740 · Premium S Süt 21 Yemi","https://www.cpyem.com.tr/premium-s-sut21",None],
["9730 · Premium Simental Süt 19 Yemi","https://www.cpyem.com.tr/premium-simental-sut19",None],
["5780 · Premium Süt 23 Yemi","https://www.cpyem.com.tr/premium-sut23",None],
["5750 · Premium Süt 25 Yemi","https://www.cpyem.com.tr/premium-sut25",None],
["5760 · Premium Kuru Dönem Anyonik Yemi","https://www.cpyem.com.tr/premium-kuru-donem-anyonik",None],
["5770 · Premium Düve Yemi","https://www.cpyem.com.tr/premium-duve-yemi",None],
["5731 · Uluslararası Süt 18 Yemi","https://www.cpyem.com.tr/uluslararasi-sut18",18],
["5791 · Uluslararası Süt 19 Yemi","https://www.cpyem.com.tr/uluslararasi-sut19",19],
["5741 · Uluslararası Süt 21 Yemi","https://www.cpyem.com.tr/uluslararasi-sut21",21],
["5732 · Klasik Süt 19 Yemi","https://www.cpyem.com.tr/klasik-sut19",19],
["5734 · Klasik Süt 20 Yemi","https://www.cpyem.com.tr/klasik-sut20",20],
["5761 · Gebe Sığır Yemi","https://www.cpyem.com.tr/gebe-sigir-yemi",None],
["5771 · Uluslararası Düve Yemi","https://www.cpyem.com.tr/uluslararasi-duve-yemi",None],
["1019 · 10NMR Süt 19 Yemi","https://www.cpyem.com.tr/10nmr-sut19",19],
["1021 · 10NMR Süt 21 Yemi","https://www.cpyem.com.tr/10nmr-sut21",21],
["1016 · 10NMR Düve Yemi","https://www.cpyem.com.tr/10nmr-duve-yemi",None],
["7791 · Aksiyon Süt 19 Yemi","https://www.cpyem.com.tr/aksiyon-sut19",19],
["7741 · Aksiyon Süt 21 Yemi","https://www.cpyem.com.tr/aksiyon-sut21",21],
["3821 · Uluslararası Besi Geliştirme Yemi (Toz)","https://www.cpyem.com.tr/uluslararasi-besi-gelistirme-yemi-toz",None],
["5821 · Uluslararası Besi Geliştirme Yemi (Pelet)","https://www.cpyem.com.tr/uluslararasi-besi-gelistirme-yemi-pelet",None],
["3831 · Uluslararası Besi Bitirme Yemi (Toz)","https://www.cpyem.com.tr/uluslararasi-besi-bitirme-yemi-toz",None],
["5831 · Uluslararası Besi Bitirme Yemi (Pelet)","https://www.cpyem.com.tr/uluslararasi-besi-bitirme-yemi-pelet",None],
["5824 · Besi Geliştirme Yemi S (Pelet)","https://www.cpyem.com.tr/besi-gelistirme-yemi-s-pelet",None],
["5084 · Konsantre Besi Yemi (Pelet)","https://www.cpyem.com.tr/konsantre-besi-yemi-pelet",21],
["7821 · Aksiyon Besi Geliştirme Yemi (Pelet)","https://www.cpyem.com.tr/aksiyon-besi-gelistirme-yemi-pelet",None],
["6821 · Aksiyon Besi Geliştirme Yemi (Toz)","https://www.cpyem.com.tr/aksiyon-besi-gelistirme-yemi-toz",None],
["7831 · Aksiyon Besi Bitirme Yemi (Pelet)","https://www.cpyem.com.tr/aksiyon-besi-bitirme-yemi-pelet",None],
["1082 · 10NMR Besi Geliştirme Yemi (Pelet)","https://www.cpyem.com.tr/10nmr-besi-gelistirme-yemi-pelet",None],
["1083 · 10NMR Besi Bitirme Yemi (Pelet)","https://www.cpyem.com.tr/10nmr-besi-bitirme-yemi-pelet",None],
["5820 · Premium Besi Yemi (Pelet)","https://www.cpyem.com.tr/premium-besi-yemi-pelet",None],
["5701 · Buzağı Başlangıç Yemi","https://www.cpyem.com.tr/buzagi-baslangic-yemi",None],
["5711 · Buzağı Büyütme Yemi","https://www.cpyem.com.tr/buzagi-buyutme-yemi",None],
["7711 · Aksiyon Buzağı Büyütme Yemi","https://www.cpyem.com.tr/aksiyon-buzagi-buyutme-yemi",None],
["1071 · 10NMR Buzağı Büyütme Yemi","https://www.cpyem.com.tr/10nmr-buzagi-buyutme-yemi",None]]


# active: 0 archived, 1 ration-ready, 2 catalog only until analysis is supplied.
LINKS = {'CP Yem · '+name:url for name,url,_ in CP_PRODUCTS}

def seed(c):
    seed_labels(c)
    # Upgrade only the untouched, pending bag profile. Preserve ID and custom analyses.
    source = ('CP Yem · Pelet · eNDF etkinliği %25,40 (tahmini, Sunar 15.26 referansı). '
              'Kullanıcı analizi (ürün bazında): rutubet %11,97, HP %17, NDF %24,93, '
              'ADF %8,64, nişasta %28, Ca %1,01, P %0,61. 2685 kcal/kg ME kabul edildi. '
              'Na %0,35 önceki parti etiketinden.')
    c.execute("""update feed_catalog set active=1, processing_method='Pelet', source=?,
        dm_pct=88.03, cp_pct=19.31, ndf_pct=28.32, effective_ndf_pct=25.40,
        me_mcal_kg=3.050, starch_pct=31.81, fat_pct=3.20, ash_pct=7.92,
        ca_pct=1.147, p_pct=0.693, na_pct=0.398,
        label_me_kcal_kg_as_fed=2685, label_crude_fiber_pct_as_fed=6.23,
        label_fat_pct_as_fed=2.82, label_ash_pct_as_fed=6.97
        where name='CP Yem · 5810 · Premium Sığır Besi Başlangıç Tamamlayıcı Yemi'
        and active=2 and source='CP Yem · Parti 890 · Etiket: HP %17 · Ca %0,90 · P %0,52'
        and label_cp_pct_as_fed=17 and label_crude_fiber_pct_as_fed=8.2
        and label_fat_pct_as_fed=2.6 and label_ash_pct_as_fed=7.5 and label_sodium_pct_as_fed=.35
        and label_me_kcal_kg_as_fed=0 and ndf_pct=0 and effective_ndf_pct=0
        and starch_pct=0 and me_mcal_kg=0 and coalesce(processing_method,'')=''
        and (dm_pct,cp_pct,ca_pct,p_pct,na_pct,fat_pct,ash_pct) in
        ((0,0,0,0,0,0,0),(88,19.32,1.023,.591,.398,2.95,8.52))""",(source,))

def seed_labels(c):
    seed_original(c)
    key = 'cp_labels_115'
    if c.execute('select 1 from settings where setting_key=?',(key,)).fetchone():
        return
    name = 'CP Yem · 5810 · Premium Sığır Besi Başlangıç Tamamlayıcı Yemi'
    if not c.execute("select 1 from feed_catalog where upper(name) like '%CP%5810%'").fetchone():
        c.execute("insert into feed_catalog(name,category,source,active) values(?,'Ticari Karma Yem','CP Yem',2)",(name,))
    # Bag guarantees only; keep DM-based ration columns untouched.
    for product, fiber, ash, fat, sodium, source in [
        (name,8.20,7.50,2.60,0.35,'CP Yem · Parti 890 · Etiket: HP %17 · Ca %0,90 · P %0,52'),
        ('CP Yem · 5711 · Buzağı Büyütme Yemi',9.60,7.80,2.65,0.36,
         'CP Yem · Parti 194 · Etiket: HP %17 · Ca %0,99 · P %0,51')]:
        c.execute("""update feed_catalog set label_cp_pct_as_fed=17,label_crude_fiber_pct_as_fed=?,
                     label_ash_pct_as_fed=?,label_fat_pct_as_fed=?,label_sodium_pct_as_fed=?,source=?
                     where name=? and active=2 and source='CP Yem' and coalesce(label_cp_pct_as_fed,0)=0
                     and coalesce(label_crude_fiber_pct_as_fed,0)=0 and coalesce(label_ash_pct_as_fed,0)=0
                     and coalesce(label_fat_pct_as_fed,0)=0 and coalesce(label_sodium_pct_as_fed,0)=0""",
                  (fiber,ash,fat,sodium,source,product))
    c.execute("insert or ignore into settings values(?,'1')",(key,))

def seed_original(c):
    key = 'cp_products_seeded_114'
    if c.execute('select 1 from settings where setting_key=?',(key,)).fetchone():
        return
    existing = {r[0].strip().casefold() for r in c.execute('select name from feed_catalog')}
    c.executemany("insert or ignore into feed_catalog(name,category,source,active) values(?,'Ticari Karma Yem','CP Yem',2)",
                  [(name,) for name in LINKS if name.casefold() not in existing and ("CP Yem · "+name.split(" · ",2)[2]).casefold() not in existing])
    c.execute("insert or ignore into settings(setting_key,setting_value) values(?,'1')",(key,))

def editor(name):
    url = LINKS.get(name)
    link = f'<a target="_blank" rel="noopener" href="{url}">Üretici sayfası ↗</a>' if url else ''
    return link + """<script>
    document.addEventListener('DOMContentLoaded',()=>{
      const form=document.querySelector('form[action="/feed/edit"]'), f=form.elements;
      const note=document.createElement('p');note.className='full';note.hidden=true;form.prepend(note);
      function convert(){
        note.hidden=false;
        const dm=+f.dm_pct.value,hp=+f.label_cp_pct_as_fed.value,me=+f.label_me_kcal_kg_as_fed.value;
        f.cp_pct.value=dm>0&&hp>0?(100*hp/dm).toFixed(2):'';
        f.me_mcal_kg.value=dm>0&&me>0?(me/(10*dm)).toFixed(3):'';
        note.textContent='Etiket HP (%) ve ME (kcal/kg) ürün bazında, KM (%) analizden girilir. Diğer besin yüzdelerini KM bazında tamamlayın. '+(dm&&hp?'HP: %'+f.cp_pct.value+' KM. ':'')+(dm&&me?'ME: '+f.me_mcal_kg.value+' Mcal/kg KM.':'');
      }
      form.addEventListener('input',convert);convert();
    });
    </script>"""
