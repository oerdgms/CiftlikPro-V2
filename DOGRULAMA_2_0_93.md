# 2.0.93 — Görüntülü Hayvan Analizi

## Eklenen iş akışı

- **Modüller > Görüntülü Analiz** ve sol menüdeki **Besi > Görüntülü Analiz** bağlantısı aynı çalışma alanını açar.
- Aktif yetişkin veya buzağı seçilerek yan görünüm fotoğrafı ve yüz/baş referansı eklenir. Dosya alanı telefonda kamerayı zorla açmaz; iOS/Android seçim menüsünü kullanır.
- Herd Scan, Beefie3D, CattleWeight AI, 406 Bovine, ÇIRAQ veya başka bir kaynaktan gelen kilo/BCS sonucu kaynak adıyla saklanabilir. Dış kayıt/iş numarası ve güven oranı tutulur.
- Hayvan ve buzağı kartı son görsel kilo, BCS ve yüz referansı sayısını gösterir; yeni kayıt ekranına doğrudan bağlanır.
- Aynı hayvanın farklı günlerdeki fotoğraf sonuçları geçmişte kalır. CSV dışa aktarma; kayıt, küpe, kaynak, ham/kalibre kilo, gerçek tartım, BCS, hata, doğruluk ve referans sayısını verir.

## Ölçüm güvenliği

- **Tahmini kilo**, normal `weights` / `calf_weights` tablolarına yazılmaz. Bu nedenle doğrulanmamış görüntü sonucu GCAA, rasyon, finans veya satış hesabını değiştirmez.
- Aynı kayıt içinde **Gerçek Tartım** girilirse yalnız bu değer normal kilo geçmişine eklenir. O tarihte zaten tartım varsa mevcut değer kullanılır; çelişen ikinci değer reddedilir.
- Tahmin ve gerçek tartım birlikteyse sapma ile doğruluk hesaplanır. Aynı sonuç kaynağında üç doğrulama oluştuğunda ortalama sapma sonraki tahminlere işletme düzeltmesi olarak uygulanır.
- Yüz fotoğrafı seçilmiş, kimliği kullanıcı tarafından doğrulanmış hayvana bağlanır. Üç referans veri setini hazır sayar. Eğitilmiş model/API olmadan otomatik kimlik sonucu üretilmez.

## Veri ve çoklu işletme

- `animal_vision_analyses` tablosu her işletmenin kendi SQLite veritabanında oluşturulur.
- Görüntüler işletmenin kendi uploads klasöründe WebP olarak saklanır. Başka işletmenin sayfası, kaydı veya kalibrasyon katsayısı ile karışmaz.
- Bir görsel analiz kaydı silindiğinde ona ait yan/yüz dosyaları silinir. Gerçek tartım geçmişi korunur; böylece bir doğrulama tartımı yanlışlıkla kaybolmaz.
- Windows paketleme tanımı yeni modülü gizli içe aktarma listesine ekler.

## Kontroller

- Yeni modül için şema, menü/profil/mobil erişimi, tahmin–tartım ayrımı, mevcut tartımın yeniden kullanılması, çelişen tartımın reddi, üç örnekli kalibrasyon, yüz referansı hazırlığı, fotoğraf temizliği, CSRF, CSV ve çoklu işletme ayrımı otomatik testlerle kapsanır.
- Tam regresyon paketi Python 3.12 altında çalıştırıldı: **597 testin 597'si geçti**.
- Gerçek QR ve DataMatrix görüntüleri `zxing-cpp 2.3.0` ile çözümlenerek hayvan kartına yönlendirme de tam regresyon içinde doğrulandı.
- Kaynak tutarlılığı `python scripts/sync_release.py --check` ile denetlenir.
- Windows EXE derlemesi ve fiziksel iPhone/Android kamera testi bu ortamda yapılmaz; GitHub Actions kurulum paketini üretir.
