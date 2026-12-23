/* Installation and update UI only. No offline record store or replay queue. */
(() => {
  'use strict';
  let promptEvent = null, registration = null, registrationError = false;
  let dirty = false, updateAvailable = false, previousFocus = null;
  const standalone = () => matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  const ios = () => /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault(); promptEvent = event; refresh();
  });
  window.addEventListener('appinstalled', () => { promptEvent = null; refresh(true); });
  function refresh(installed = false) {
    const state = document.querySelector('#cpPwaStatus');
    const action = document.querySelector('#cpPwaInstall');
    if (!state || !action) return;
    const added = installed || standalone();
    state.textContent = added ? 'Ana ekran uygulaması açık / yükleme tamamlandı.' : !isSecureContext
      ? 'Tam PWA desteği için bu sayfayı HTTPS adresinden açın. Mevcut HTTP adresinde normal kullanım devam eder.'
      : registrationError ? 'Çevrimdışı ekran hazırlanamadı. Bağlantıyı kontrol edip sayfayı yeniden açın.'
      : registration?.active ? 'Güvenli bağlantı ve çevrimdışı bağlantı ekranı hazır.' : 'Güvenli bağlantı hazır. Ana ekrana ekleyebilirsiniz.';
    action.hidden = added || !promptEvent || !isSecureContext;
    const guide = document.querySelector('#cpPwaGuide');
    guide.textContent = added ? 'Çiftlik sunucusu açık ve ağ / VPN bağlantısı etkin olmalıdır.'
      : ios() ? 'iPhone / iPad: Safari’de Paylaş → Ana Ekrana Ekle. Sunuluyorsa “Web Uygulaması Olarak Aç” seçeneğini açık tutun.'
      : 'Android: Chrome menüsü → Uygulamayı yükle / Ana ekrana ekle. Bilgisayarda tarayıcının yükleme simgesini kullanabilirsiniz.';
    document.querySelectorAll('[data-cp-pwa-open]').forEach(button => {
      button.hidden = false;
      button.textContent = added ? 'Sistem durumu ve güncellemeler' : 'Ana ekrana ekle';
    });
  }
  function init() {
    const config = document.querySelector('#cpAppConfig');
    if (!config) return;
    const build = JSON.parse(config.textContent).build;
    const dialog = document.createElement('dialog');
    dialog.id = 'cpPwaDialog'; dialog.className = 'cp-pwa-dialog';
    dialog.setAttribute('aria-labelledby','cpPwaTitle');
    dialog.innerHTML = '<div class="cp-pwa-heading"><img src="/app-assets/icon-192.png" width="48" height="48" alt=""><div><h2 id="cpPwaTitle">Sistem durumu</h2><small>ÇiftlikPro · Güncellemeler</small></div><button type="button" id="cpPwaClose" aria-label="Kapat">×</button></div><p class="cp-pwa-note" id="cpConnection"></p><p id="cpBackup" hidden></p><small id="cpPwaBuild"></small><div class="cp-pwa-update"><button type="button" id="cpPwaCheck">Güncellemeyi kontrol et</button><button type="button" id="cpPwaReload" hidden>Yeni sürümü aç</button><p id="cpPwaUpdateStatus" role="status" aria-live="polite"></p></div><details><summary>Bu sürümde neler değişti?</summary><p>2.0.138 · Gebelik işlemleri paneli.</p><p>2.0.131 · Hayvana özel tohumlama geçmişi.</p><p>2.0.130 · Dişi buzağıların düve listesine geçişi.</p><p>2.0.129 · Finans raporundan kayda git ve geri dön.</p><p>2.0.128 · Finans raporunda kategori işlem detayları.</p><p>2.0.127 · İşletme seçimi yan menü ve Ayarlar’da.</p><p>2.0.126 · Aylık finans raporu ve kategori toplamları.</p><p>2.0.125 · Rasyon açıklamaları ve Solver sonucu yem tablosunun altında.</p><p>2.0.124 · Masaüstünde sabit rasyon hedefleri ve tek işlem çubuğu.</p><p>2.0.123 · Geniş rasyon çalışma masası.</p><p>2.0.122 · Masaüstünde hızlı yem ekleme.</p><p>2.0.121 · CP 5810 · Pelet analiz değerleri ve tahmini %25,40 eNDF etkinliği</p><p>2.0.120 · Otomatik yeniden bağlantı.</p><p>2.0.119 · Rasyon Çöz kataloğu.</p><p>2.0.118 · Rasyon düzenleme ve Yem Havuzu.</p><p>2.0.117 · Faturalarda yem adı ve koduyla arama.</p><p>2.0.116 · Yem kartında deneme rasyonu ve besin kaynakları.</p><p>2.0.115 · CP Yem 5810 ve 5711 etiketleri.</p><p>2.0.114 · CP Yem ürünleri ana yem kataloğunda.</p><p>2.0.113 · İlk açılışta işletme ve yönetici hesabı kurulumu.</p><p>2.0.112 · CP Yem ürünleri ve etiket dönüşümü.</p><p>2.0.111 · Sunucu yanıt süresi, son yedek zamanı ve açık sayfalar için sürüm bildirimi.</p><p>2.0.110 · Üreme listesinden hayvan kartına doğrudan geçiş.</p><p>2.0.109 · İki eski Kolibin kaydını birlikte onaylama.</p></details><details><summary>Kurulum ve bağlantı</summary><p id="cpPwaStatus" role="status"></p><p id="cpPwaGuide"></p><button type="button" id="cpPwaInstall" hidden>Uygulamayı yükle</button><details id="cpPwaHttps"><summary>HTTPS bağlantısını hazırlama</summary><p>Çiftlik bilgisayarında Tailscale Serve ile HTTPS adresi oluşturabilirsiniz. Kurulum paketindeki PWA_KURULUM.md dosyasını izleyin. Telefonda bu yeni adresi kullanın; Tailscale bağlantısı açık kalmalı.</p></details><p class="cp-pwa-note">Bağlantı kesildiğinde yeniden bağlanma ekranı gösterilir. Kayıtları görüntülemek ve kaydetmek için çiftlik sunucusuna bağlantı gerekir.</p></details><button type="button" id="cpCache" hidden>Uygulama önbelleğini yenile</button><small role="status" id="cpCacheInfo"></small>';
    document.body.append(dialog);
    document.querySelector('#cpPwaBuild').textContent = build;
    const menu = document.querySelector('#cpRefMenu');
    if (menu && !menu.querySelector('[data-cp-pwa-open]')) {
      const button = document.createElement('button'); button.type = 'button';
      button.className = 'cp-pwa-entry'; button.dataset.cpPwaOpen = '';
      menu.insertBefore(button,menu.querySelector('.cp-ref-logout'));
    }
    document.addEventListener('click', event => {
      if (!event.target.closest('[data-cp-pwa-open]')) return;
      event.preventDefault(); previousFocus = document.activeElement;
      if (menu?.contains(previousFocus)) {
        document.querySelector('#cpCloseMenu')?.click();
        previousFocus = document.querySelector('#cpOpenMenu');
      }
      refresh(); if (!dialog.open) dialog.showModal(); check(); backup();
    });
    document.querySelector('#cpPwaClose').addEventListener('click',() => dialog.close());
    dialog.addEventListener('close',() => previousFocus?.focus());
    document.querySelector('#cpPwaInstall').addEventListener('click',async () => {
      if (!promptEvent) return;
      const event = promptEvent; promptEvent = null;
      try { await event.prompt(); const choice = await event.userChoice; refresh(choice.outcome === 'accepted'); }
      catch (_) { refresh(); }
    });
    const markDirty = event => { if (!dialog.contains(event.target) && event.target.closest('form')) dirty = true; };
    document.addEventListener('input', markDirty);
    document.addEventListener('change', markDirty);
    const toast = document.createElement('button');
    toast.id='cpUpdateNotice'; toast.hidden=true; toast.type='button';
    toast.textContent='Sunucu sürümü değişti · Güncellemeyi gör';
    toast.addEventListener('click',()=>{dialog.showModal();check();backup();});
    document.body.append(toast);
    dialog.addEventListener('close',()=>{toast.hidden=true;});
    const connection=dialog.querySelector('#cpConnection');
    async function backup(){
      const line=dialog.querySelector('#cpBackup');
      line.hidden=true;
      try {
        const res=await fetch('/app-backup-status.json',{cache:'no-store',redirect:'error'});
        if(!res.ok)return;
        const info=await res.json();
        line.textContent=info.error?'Yedek bilgisi okunamadı.':info.latest?'Son yedek dosyası: '+new Date(info.latest*1000).toLocaleString('tr-TR'):'Yedek klasöründe dosya bulunamadı.';
        line.hidden=false;
      }catch(_){}
    }
    const cacheButton=dialog.querySelector('#cpCache');
    cacheButton.hidden=!isSecureContext || !('caches' in window);
    cacheButton.onclick=async()=>{
      const note=dialog.querySelector('#cpCacheInfo');
      cacheButton.disabled=true;
      try{
        const keys=(await caches.keys()).filter(k=>k.startsWith('ciftlikpro-app-edition-'));
        if(!keys.length){note.textContent='Uygulama önbelleği bulunamadı.';return;}
        for(const key of keys){
          const cache=await caches.open(key);
          const files=(await cache.keys()).filter(r=>new URL(r.url).pathname.startsWith('/app-assets/'));
          if(files.length)await cache.addAll(files.map(r=>new Request(r,{cache:'reload'})));
        }
        note.textContent='Uygulama önbelleği yenilendi.';
      }catch(_){note.textContent='Yenilenemedi. Bağlantıyı kontrol edin.';}
      finally{cacheButton.disabled=false;}
    };
    let lastCheck=Date.now(), notifiedBuild=null;
    document.querySelector('#cpPwaCheck').addEventListener('click',()=>check());
    function resume(){
      if(!document.hidden && Date.now()-lastCheck>30000)check();
    }
    document.addEventListener('visibilitychange',resume);
    window.addEventListener('pageshow',e=>{if(e.persisted)check();});
    window.addEventListener('online',()=>check());
    setInterval(()=>{if(!document.hidden && Date.now()-lastCheck>=120000)check();},120000);
    async function check(){
      const button = document.querySelector('#cpPwaCheck'), status = document.querySelector('#cpPwaUpdateStatus');
      if(button.disabled)return;
      lastCheck=Date.now();
      const start=performance.now();
      connection.textContent='Sunucu kontrol ediliyor…';
      button.disabled = true; status.textContent = 'Kontrol ediliyor…';
      const controller = new AbortController(), timeout = setTimeout(() => controller.abort(),6000);
      try {
        const response = await fetch('/app-build.json',{cache:'no-store',signal:controller.signal});
        if (!response.ok) throw Error('unreachable');
        const metadata = await response.json();
        if (metadata.app !== 'CiftlikPro' || !metadata.build) throw Error('invalid');
        connection.textContent='Bağlı · Sunucu yanıtı '+Math.round(performance.now()-start)+' ms';
        dialog.querySelector('#cpPwaBuild').textContent='Açık sayfa: '+build+' · Sunucu: '+metadata.build;
        updateAvailable = metadata.build !== build;
        if(!updateAvailable || dialog.open)toast.hidden=true;
        else if(notifiedBuild!==metadata.build){
          notifiedBuild=metadata.build;
          toast.hidden=false;
          setTimeout(()=>{toast.hidden=true;},10000);
        }
        status.textContent = updateAvailable ? 'Yeni sürüm hazır. Kaydedilmemiş değişikliklerinizi kaydettikten sonra açın.' : 'Güncel sürümü kullanıyorsunuz.';
        document.querySelector('#cpPwaReload').hidden = !updateAvailable;
        // Do not tie the bounded server probe to the worker update network request.
        registration?.update().catch(() => {});
      } catch (_) { connection.textContent='Bağlantı doğrulanamadı'; toast.hidden=true;
        dialog.querySelector('#cpPwaReload').hidden=true;
        status.textContent = 'Sunucuya ulaşılamadı. Ağ / VPN bağlantısını kontrol edin.'; }
      finally { clearTimeout(timeout); button.disabled = false; }
    }
    document.querySelector('#cpPwaReload').addEventListener('click',() => {
      if (!updateAvailable) return;
      if (dirty && !window.confirm('Bu sayfada değişiklik yaptınız. Kaydedilmeyen bilgiler kaybolabilir. Yeni sürüm açılsın mı?')) return;
      location.reload();
    });
    if ('serviceWorker' in navigator && isSecureContext) {
      navigator.serviceWorker.register('/app-service-worker.js',{scope:'/',updateViaCache:'none'})
        .then(value => { registration = value; registration.addEventListener('updatefound',() => {
          const worker = registration.installing;
          worker?.addEventListener('statechange',() => { if (worker.state === 'activated') refresh(); });
        }); refresh(); })
        .catch(() => { registrationError = true; refresh(); });
      // Activation never reloads an open form.
      navigator.serviceWorker.addEventListener('controllerchange',() => refresh());
    }
    matchMedia('(display-mode: standalone)').addEventListener('change',() => refresh());
    refresh();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded',init);
  else init();
})();
