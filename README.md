# Lunax Note

**Yerel, sıfır API anahtarlı Red Moon Çalışma Defteri, Test Stüdyosu & Çok Platformlu Sınav Uygulaması (Fedora `.rpm` · Windows `.exe` · Android `.apk`).**

Lunax Note; ders notlarınızı, PDF'lerinizi, web bağlantılarınızı ve Google NotebookLM içeriklerinizi tek çalışma alanında toplayan, bilgisayarınızda zaten açık olan CLI oturumlarınız (**Claude Code**, **Gemini CLI**, **OpenAI Codex**, **Google Antigravity**, **Özel CLI**) veya doğrudan **Gemini AI Studio / Anthropic Claude API anahtarlarınız** üzerinden **Çoktan Seçmeli**, **Kod Yazmalı**, **Karışık Sınav**, **Çalışma Rehberi** ve **Flashcard** üreten yerel öncelikli bir eğitim platformudur.

![Lunax Note v3 Test Stüdyosu](docs/preview.png)

---

## v3.4.0 Kişisel Google NotebookLM Takeout İçe Aktarıcı & `gcloud` Enterprise Tespiti

- **Google NotebookLM Takeout (`.zip`) Toplu İçe Aktarıcı (`/api/notebooklm/import-takeout`):** Kişisel `notebooklm.google.com` hesabından Google Takeout ile indirilen `.zip` arşivini klasör yapısına göre otomatik çalışma defterlerine ayırır; Markdown, JSON, PDF, DOCX, PPTX, TXT ve HTML kaynaklarını güvenli boyut/şifre/bozuk arşiv denetimleriyle tek seferde içe aktarır.
- **150 MB Auto-Gzip Sürükle-Bırak & Hızlı Bağlantılar:** NotebookLM içe aktarma modalında 150 MB'a kadar otomatik gzip sıkıştırmalı sürükle-bırak/dosya seçme alanı (`#nlmTakeoutDrop`) ile doğrudan `notebooklm.google.com` ve `takeout.google.com/settings/takeout/custom/notebooklm` kısayolları eklendi.
- **`gcloud` CLI Hesap/Proje & Resmi Enterprise API Tespiti:** Aktif `gcloud` hesabı ve proje kimliği otomatik algılanır (`GET /api/credentials`, `GET /api/notebooklm/cloud`); resmi `global-discoveryengine.googleapis.com/v1alpha/.../notebooks:listRecentlyViewed` uç noktası üzerinden Enterprise API yetkisi olmayan kişisel projelerde `enterprise_blocked` durumu ve net Türkçe yönlendirme gösterilir.

## v3.3.1 Dürüst Gemini Algılama & Otomatik Sağlayıcı Devri

- **Gemini CLI:** Google bireysel Gemini CLI OAuth girişini kapattı. Yalnız `~/.gemini/oauth_creds.json` varsa Gemini artık "hazır" sayılmaz; `GEMINI_API_KEY` ya da `GOOGLE_CLOUD_PROJECT` gerekir. Yerine Google Antigravity (`agy`) veya Claude Code CLI önerilir.
- **Otomatik devir:** Seçili motor hazır değilse veya hata verirse üretim (test paketi, AI Koç, çalışma rehberi, bilgi kartı, defter sohbeti) hazır olan diğer motorla sürer; yanıt `fallback_from` / `fallback_reason` taşır ve arayüz "Otomatik sağlayıcı geçişi" bildirimi gösterir. Ayarlar'daki **Test Et** düğmesi devir yapmaz, yalnız seçilen motoru dener.
- **Bayat tercih onarımı:** Tarayıcıda kayıtlı sağlayıcı artık hazır değilse ve başka hazır motor varsa tercih kendiliğinden **Otomatik**'e döner.

## v3.3.0 Akıllı Tekrar (SRS), Telafi Akışı, Güvenli Paket İçe Aktarma & Çevrimdışı QR

Öğrenme döngüsünü kapatan aralıklı tekrar (Leitner), hedef odaklı telafi oturumları, haricî paket güvenlik kapısı ve çevrimdışı LAN QR eşleştirme eklendi:

- **Leitner / SRS 5 Kutulu Bilgi Kartları:** Kartlar 5 kutulu aralıklı tekrar zamanlamasıyla (`box`, `reviews`, `due_at`, `reset_srs`) yönetilir; **Bugün (`due`)** filtresi ve defter kartlarında vadesi gelen kart sayacı (`due_count`) eklendi.
- **"İşaretlileri Çöz" Kısmi Oturum Modu:** Sınav paket kartından ve sonuç ekranından (`#resRetryFlaggedBtn`) yalnızca işaretlenmiş soruları içeren odaklanmış kısmi oturum başlatılabilir.
- **Analiz → Zayıf Konu Telafisi:** Analiz görünümünden tek tıkla **"Zayıf Soruları Hemen Çöz"** (`#analyticsPracticeWeakBtn`, `primary_weak_pack_id` / `primary_weak_question_ids`) ve zayıf konulara göre önceden doldurulmuş otomatik taslaklı AI telafi testi oluşturma akışı eklendi.
- **Haricî `.lunax.zip` Kod Güvenlik Onayı & AST Risk Taraması:** Çalıştırılabilir kod soruları barındıran haricî `.lunax.zip` paketleri içe aktarılmadan önce bilgilendirici AST risk taramasından (`risky_calls`, `runs_code`) geçer ve kullanıcı onayı (`#importConfirmModal`, `?confirm=1`) olmadan kaydedilmez.
- **Çevrimdışı LAN QR Kod Eşleştirme:** Haricî CDN gerektirmeyen MIT lisanslı `static/vendor/qrcode.js` ile LAN paylaşım bağlantısı SVG QR kod olarak yerel üretilir.
- **AI Sağlayıcı & Doğrulama Kapısı:** `agy` CLI öncelik sırası ve `--model` / `--disable-slash-commands` bayrak desteği eklendi; LLM kod sorularında `starter_code`'un kendisinin testten geçmesini reddeden negatif doğrulama, `ast.Assert` denetimi ve `question_mode` doğrulama kapısı getirildi.
- **PPTX Konuşmacı Notları & `gcloud` Önbellek:** Sunum ayrıştırıcısı `_rels` ilişkileri üzerinden slayt konuşmacı notlarını (`notesSlides`) da çıkarır; `gcloud` kimlik/durum sorguları 30 sn önbelleklenerek arayüz yanıt süresi hızlandırıldı.

## v3.2.0 Derin Güvenlik, Masaüstü Native & UX İyileştirmeleri

İki ajanlı derin hata ayıklama ve mimari inceleme turu sonucunda tüm platformlarda güvenlik, kararlılık ve ergonomi sertleştirildi:

- **Fedora GTK4 / WebKit6 Native Deneyim:** İndirmeler için yerel GTK4 dosya kaydetme diyaloğu (`Gtk.FileDialog`) ve `Adw.ToastOverlay` üzerinden anlık masaüstü bildirimleri eklendi.
- **Windows Frozen EXE & İndirme Düzeltmesi:** PyInstaller paketli `.exe` içinde izole Python kod çalıştırma harness'ı (`runner.py`) kararlı hâle getirildi; `pywebview` üzerinde `ALLOW_DOWNLOADS` etkinleştirilerek `.lunax.zip` / sıkıştırılmış dosya indirmeleri düzeltildi.
- **Sıkı Sunucu Güvenliği (`Host` + Port-Sıkı `Origin` + Dinamik `lan_ips` + SSRF):** DNS rebinding'e karşı `Host` başlığı doğrulaması, yerel portlar arası çapraz erişimi engelleyen port-sıkı `Origin` denetimi, ağ değişimlerini izleyen dinamik `lan_ips` yenilemesi ve çalışma defteri URL kazıyıcısında iç ağ/loopback adreslerini engelleyen SSRF koruması (`url_blocked`) eklendi.
- **`#token=` LAN Eşleştirme & Erişim Kodu Modalı:** Paylaşım bağlantıları sunucu loglarına ve Referer başlığına sızmayan `#token=` hash biçimine taşındı (eski `?token=` uyumlu + `replaceState` temizliği); `401` yanıtında açılan **Erişim Kodu** modalı ve opt-in **"Bu cihazda hatırla"** (`localStorage` + *Unut* düğmesi; varsayılan `sessionStorage`) eklendi.
- **Pomodoro & Flashcard Akışı:** Pomodoro oturumları `session_id` ile tekilleştirildi (`deduplicated`) ve kapalı/arka plan sekme süre telafisi eklendi; Bilgi Kartlarında `Space` tuşu/filtre çakışmaları giderildi, `1`/`2`/`3` hızlı değerlendirme kısayolları ve deste ustalık özeti eklendi.
- **390px Mobil Topbar / A11y & Dayanıklı Ayrıştırıcı + CI:** 390px dar ekranlarda yatay taşmayı önleyen responsive topbar ve erişilebilirlik iyileştirmeleri; bozuk Office/ZIP dosyalarında güvenli `file_corrupt` hata yönetimi; Node 24 uyumlu GitHub Actions eylemleri ve Gradle 429 hız sınırına karşı otomatik yeniden denemeli APK derlemesi.

## v3.1.1 Güvenlik Sertleştirmesi

- **Origin allowlist:** CORS artık `*` değil. Yalnız yerel (`127.0.0.1`, `localhost`, `::1`), mobil WebView (`capacitor://localhost`, `ionic://localhost`, `http(s)://localhost`) ve `--lan` modunda sunucunun kendi LAN adresi:portu kabul edilir. Başka bir siteden gelen API isteği (ör. `https://evil.example`) ve Origin'siz `Sec-Fetch-Site: cross-site` istekleri `403` alır; ön kontrol (`OPTIONS`) de reddedilir.
- **`--lan` eşleştirme token'ı:** `--lan` ile başlatılan sunucu açılışta bir token üretir (`[Lunax Note] LAN Token: …`) veya `KODLAB_LAN_TOKEN` ortam değişkenini kullanır. Bu bilgisayar dışındaki cihazların `/api/*` istekleri `X-Lunax-Token` başlığı (veya `?token=`) olmadan `401` alır; `/api/health` açık kalır ve `auth_required: true` döner.
- Token yalnız bu bilgisayardan (loopback) `/api/network-info` ile okunur ve Sağlayıcılar → Yerel Ağ kartında tek tıkla kopyalanır. Android uygulamasında **PC → LAN Eşleştirme Token'ı** alanına yapıştırılır; PC Studio bağlantıları token'ı `?token=` ile taşır.

## v3.1.0 Yenilikleri

- **>20 MB Akıllı Sıkıştırma & Paylaşım (`/api/compress-file`):** 20 MB üstü büyük dosyalar yüklenirken otomatik `gzip` ile aktarılır; ayrıca PDF dosyaları Ghostscript ile optimize edilip diğer büyük dosyalar yüksek oranlı `.zip` arşivine sıkıştırılarak paylaşım limitlerinin (<18–20 MB) altına indirilir.
- **Genişletilmiş Belge Ayrıştırıcıları (`/api/extract-file`):** `.pdf`, `.py`, `.md`, `.txt`, `.ipynb` yanında artık `.pptx`, `.docx`, `.odt`, `.odp` ve çoklu belge içeren `.zip` arşivleri doğrudan okunur (gzip içerik kodlaması destekli).
- **`.lunax.zip` Dışa / İçe Aktarma:** Sınav paketleri (`/api/export/pack/<id>`) ve çalışma defterleri, içinde `bundle.json` ve okunabilir `.md` çıktısıyla birlikte taşınabilir `.lunax.zip` arşivi olarak dışa ve içe aktarılabilir.
- **Çoklu Ders Desteği:** Python yanında Matematik, Fizik, Tarih, Biyoloji ve diğer genel dersler için soru ve çalışma defteri üretimi.
- **Analiz Görünümü (`/api/analytics`):** Çalışma serisi (`streak_days`), günlük ve toplam istatistikler, son 7 gün grafiği, konu bazlı performans (`topics`) ve zayıf konu tespiti (`weak_topics`).
- **Pomodoro Odak Sayacı:** Üst çubukta yerleşik Pomodoro sayacı ile çalışma/mola döngüsü takibi.
- **3 Seviyeli Bilgi Kartları (Flashcards):** *Tekrar Et / Emin Değilim / Biliyorum* değerlendirmesiyle 3 seviyeli ustalık takibi.

---

## Öne Çıkan Özellikler (v3.0.0)

### 1. Test Stüdyosu & Sırayla Soru-Soru Akış
- **Notunu At → Test Hazırla:** `.pdf`, `.py`, `.md`, `.txt`, `.ipynb` sürükle-bırak veya metin yapıştır; AI sağlayıcını ve soru tipini (`Çoktan Seçmeli`, `Kod Yazmalı`, `Karışık Sınav`) seçip anında test üret.
- **40 Yerleşik Python Sınav Sorusu (4 Paket):**
  - **Hızlı Quiz (`builtin_00_hizli_quiz`):** 12 şıklı soru (15 dk, 100p)
  - **Aşama 1 (`builtin_01_temeller`):** 10 kod sorusu
  - **Aşama 2 (`builtin_02_kontrol_fonksiyon`):** 10 kod sorusu
  - **Aşama 3 (`builtin_03_deneme_sinavi`):** 8 kod sorusu (100p)
- **Sonuç & Analiz Ekranı:** `AA`–`FF` harf notu, Doğru/Yanlış/Boş/Süre istatistikleri, **"Sadece Yanlışları Tekrar Çöz"** ve **"Yanlış Konulardan AI Test Üret"**.

### 2. NotebookLM Tarzı Çalışma Defterleri & Google NotebookLM Köprüsü
- **Çoklu Kaynak:** Tek bir deftere birden fazla PDF, kod dosyası, hazır ders notu, metin ve web sayfası URL'si ekle.
- **Çalışma Rehberi:** Tüm kaynakları özetleyen kapsamlı Türkçe çalışma kılavuzu oluştur.
- **Bilgi Kartları (Flashcards):** Etkileşimli çevirmeli (`Space` / tıklama) kartlar ve *"Biliyorum / Tekrar Et"* ustalık takibi.
- **Kaynakla Sohbet:** Yalnızca eklediğin kaynaklara dayanarak soru-cevap yap.
- **Bu Defterden Test Üret:** Birikmiş kaynaklarından tek tıkla Çoktan Seçmeli, Kod Yazmalı veya Karışık sınav başlat.
- **Google NotebookLM Enterprise API & İçe Aktarma:** `gcloud` OAuth / `GOOGLE_CLOUD_PROJECT` bağlantısı ile bulut defterlerini listele veya dışa aktarılan NotebookLM notlarını doğrudan içe aktar.

![Lunax Note Çalışma Defterleri](docs/preview_notebooks.png)

### 3. Çoklu AI Sağlayıcı & Güvenli Yerel Anahtar Deposu
- **Yerel CLI'lar:** `claude`, `gemini`, `codex`, `agy` ve özel CLI komutu (`ollama` vb.). `Otomatik` mod bir sağlayıcı hata/kota verirse sıradakine geçer.
- **Doğrudan API Desteği (`~/.config/kodlab/credentials.json`, `0600`):** Ücretsiz Google AI Studio `Gemini API Key`, Anthropic `Claude API Key`, OpenAI API Key, `GOOGLE_CLOUD_PROJECT` ve `NotebookLM OAuth Token` ayarlarını doğrudan arayüzden yönetip **"Test Et"** ile doğrulayabilirsin.

---

## İndirme & Kurulum (Fedora · Windows · Android)

Hazır paketleri [GitHub Releases](https://github.com/jagwey/kodlab/releases) sayfasından indirebilirsin:

| Platform | Paket | Özellik |
| --- | --- | --- |
| **Fedora Linux** *(Öncelikli)* | `lunax-note-3.4.0-1.fc*.noarch.rpm` | Yerel **GTK4 + Libadwaita + WebKit6** penceresi (`lunax-note`), native dosya kaydetme diyaloğu, `Adw.ToastOverlay`, `/usr/bin/lunax-note-server`, `systemd --user` servisi ve opsiyonel `ghostscript` PDF sıkıştırma desteği |
| **Windows 10/11** | `LunaxNote-Windows-x64.exe` | Tek dosyalık taşınabilir uygulama (WebView2 yerel pencere + frozen Python arka ucu + indirme desteği) |
| **Android** | `LunaxNote-Android.apk` | Çevrimdışı 12 soruluk Python Quiz + Flashcard, telefondan Gemini/Claude API ile test/kart üretimi ve aynı Wi-Fi'dan PC Lunax Note (`--lan`) bağlantısı |

### Fedora `.rpm` Kurulumu (Önerilen)
```bash
sudo dnf install ./lunax-note-3.4.0-1.fc*.noarch.rpm
lunax-note
```

### Kaynaktan Çalıştırma / Geliştirici Kurulumu
```bash
./start_kodlab.sh          # Tarayıcıda başlat (http://127.0.0.1:8765)
./start_kodlab.sh --lan    # Android eşlikçi uygulaması için yerel ağda (0.0.0.0:8765) aç
./install_desktop.sh       # Yerel GTK4 masaüstü uygulaması + systemd --user servisi kur
bash packaging/fedora/build_rpm.sh   # Yerel .noarch.rpm paketi üret (dist/ altına)
```

---

## Mimari & Dosya Yapısı

| Dosya / Dizin | Sorumluluk |
| --- | --- |
| `server.py` | Yerel/LAN HTTP API (`3.4.0`), NotebookLM Takeout `.zip` toplu içe aktarma, gzip/ZIP+Ghostscript sıkıştırma, dayanıklı `.pptx` (`_rels` konuşmacı notlu)/`.docx`/`.odt`/`.odp`/`.zip` ayrıştırıcı, AST risk taramalı `.lunax.zip` dışa/içe aktarma, `/api/analytics` (zayıf soru odakları) + idempotent Pomodoro, `Host` + port-sıkı `Origin` + dinamik `lan_ips` + `--lan` token |
| `providers.py` | Çoklu CLI (`agy` öncelikli `--model`/`--disable-slash-commands`, `claude`, `gemini`, `codex`, özel) + HTTPS API (`gemini_api`, `claude_api`) + otomatik failover + negatif `starter_code`/`ast.Assert`/`question_mode` doğrulama kapısı |
| `credentials.py` | `0600` izinli yerel anahtar/GCP/OAuth deposu (30 sn `gcloud` önbellekli) |
| `notebooks.py` | NotebookLM tarzı çalışma defterleri, 5 kutulu Leitner/SRS bilgi kartları (`due_count`), URL kazıyıcı (SSRF korumalı), rehber/flashcard/sohbet + Google Discovery Engine API |
| `runner.py` | İzole alt süreçte Python kod yürütücü ve Türkçe hata biçimlendirici |
| `seed_exam_packs.py` | 40 yerleşik soruyu (12 MCQ + 28 Kod) doğrulayan tohum betiği |
| `kodlab_desktop.py` | Fedora yerel GTK4 + Libadwaita + WebKit6 pencere kabuğu |
| `packaging/fedora/` | `kodlab.spec` (`lunax-note`) ve `build_rpm.sh` |
| `packaging/windows/` | PyInstaller + `pywebview` Windows `.exe` sarmalayıcısı |
| `mobile/` | Capacitor hibrit Android `.apk` projesi (çevrimdışı quiz/flashcard + mobil AI + PC Wi-Fi eşleştirme) |
| `PROGRESS.md` | Sürüm geçmişi ve v4+ vizyon yol haritası |

---

## Lisans

Bu proje **MIT Lisansı** altında sunulmaktadır. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.
