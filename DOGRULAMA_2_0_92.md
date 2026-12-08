# 2.0.92 — Değişiklik olduğunda stok eşitleme

## Davranış

- Ana sayfa, yem ve padok GET işlemleri önce yalnız stock_sync_state kaydını okur. Gün aynı ve ilgili veri revizyonu değişmemişse tüketim hesaplaması çalışmaz.
- Hayvan ekleme/silme, aktiflik ve padok değişimi; buzağı yetişkine aktarımı; padok/rasyon aktifliği ve adları; rasyon reçetesi ve tarihçesi; padok atamaları ve ek yem; stok hareketi ve tüketim bağlantısı değişimleri SQL tetikleyicileriyle revizyonu değiştirir.
- Yetkili POST tamamlandıktan ve işlemin veritabanı kapsamından çıkıldıktan sonra yalnız gerekiyorsa eşitleme yapılır. Web, API, içe aktarma ve toplu işlemlerde URL listesiyle sınırlı takip kullanılmaz.
- Gün değişimi yeni günün ilk ilgili GET/POST erişiminde ele alınır. Bu sürüm bağımsız bir gece yarısı zamanlayıcısı kurmaz. Program açık değilken kendi kendine geçmiş gün tüketimi oluşturmaz; mevcut işleyiş korunur.
- Kalıcı durum işletmenin kendi veritabanında saklanır. Bellek önbelleği kullanılmaz. Başka bir süreçten gelen ilgili SQL değişiklikleri de takip edilir. Eski yedek geri yüklemesi init_db sırasında gerekli tablo ve tetikleyicileri kurar.
- Aynı anda gelen ilk istekler BEGIN IMMEDIATE ile sıraya girer ve kilitten sonra durumu yeniden okur. Tüketim ve işaret aynı işlemde kaydedilir. Geri alma/hata durumunda sonraki erişim yeniden dener.
- Mevcut doğrudan sync_daily_paddock_feed_stock çağrıları zorunlu eşitlemeyi yapmaya devam eder; bugünkü başarılı işlem kalıcı durumu temiz olarak işaretler. Geçmiş gün için açık çağrı bugünün kontrolünü temizlemez.
- Loglarda hızlı kontrol “stok kontrolü”, gerçekten çağrılan eşitleme ise “stok eşitleme” başlığıyla izlenir. Buzağı yaş geçişi ve HTML oluşturma adımları korunur.

## Kontroller

İlk 7 özel test geçti: değişmeyen yenileme; ilgili veri ve ilgisiz finans değişikliği; işlem geri alma; yeni gün ve eşzamanlı 5 istek; açık eşitleme/kalıcı işaret; hata sonrası yeniden deneme; işletmelerin ayrı durumu; hayvan ekleme HTTP işlemi sonrasında tüketim ve tekrar sayfa açılışları. Tam regresyon: 591 testin tamamı geçti (341.835 saniye). Temiz veritabanıyla gerçek server.py başlangıcı HTTP sunucusuna kadar başarıyla tamamlandı.

Kullanıcının canlı veritabanı veya yedeği değiştirilmedi. Yeni sürüm ilk çalışmada kontrol tablosu/tetikleyicilerini kurar. Windows EXE derlemesi ve fiziksel mobil cihaz testi bu ortamda yapılmadı.
