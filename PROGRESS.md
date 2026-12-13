# Lunax Note — İlerleme & Gelecek Yol Haritası

## Tamamlanan Sürümler

### v1.0 — Çekirdek Red Moon Web IDE & İzole Test Koşucu
- `runner.py`: Alt süreçte izolasyon, zaman aşımı koruması, Türkçe sözdizimi/çalışma zamanı hata açıklamaları ve serbest konsol.
- `seed_exam_packs.py` (`packs/builtin_01..03`): Ders notlarına göre hazırlanmış **28 kod yazmalı Python sınav sorusu**.
- `providers.py` + `server.py`: API anahtarsız yerel CLI entegrasyonu, PDF (`pdftotext`) ve `.ipynb`/`.py`/`.md` okuma, ilerleme kaydı.

### v2.0 — Modern Test Stüdyosu & Sırayla Soru-Soru Akışı
- 3 görünümlü akış (**Test Stüdyosu → Sırayla Soru-Soru Oynatıcı → Sonuç & Analiz Ekranı**).
- `builtin_00_hizli_quiz`: **12 şıklı** hızlı quiz ile toplam **40 yerleşik soru**.
- Çoktan seçmeli (`mcq`), kod yazmalı (`code`) ve karışık (`mixed`) AI test üretimi, MCQ AI Koç, bağlantı test butonu.

### v3.0.0 — Lunax Note: NotebookLM Çalışma Defteri, Doğrudan API'ler & Üçlü Release
- **Marka:** Uygulama adı **Lunax Note** (`lunax-note`) olarak web, Fedora, Windows ve Android genelinde birleştirildi.
- **NotebookLM Tarzı Çalışma Defterleri (`notebooks.py`, `#notebooksView`):**
  - Tek defterde çoklu kaynak (PDF/dosya, web URL kazıyıcı, hazır ders notları, metin), AI Çalışma Rehberi, etkileşimli çevirmeli Bilgi Kartları (Flashcards + ustalık takibi), kaynaklara dayalı Türkçe sohbet ve defterden tek tıkla sınav paketi üretimi.
  - Resmi Google NotebookLM Enterprise Discovery Engine listeleme ve içe aktarma köprüsü (`gcloud` / OAuth + `GOOGLE_CLOUD_PROJECT`).
- **Doğrudan API Anahtarları (`credentials.py`, `providers.py`):**
  - `0600` izinli yerel anahtar deposu üzerinden `Gemini API (AI Studio)` (`gemini-2.5-flash`), `Claude API (Anthropic)`, `OpenAI API`, `GOOGLE_CLOUD_PROJECT` ve `NotebookLM OAuth Token` desteği + CLI'lar arası otomatik devir.
- **Üç Platformda Paketleme & GitHub Actions Release (`.github/workflows/release.yml`):**
  - **Fedora (Öncelikli):** Yerel **GTK4 + Libadwaita + WebKit6** uygulaması (`kodlab_desktop.py`) ve `lunax-note-3.0.0-1.fc*.noarch.rpm` (`packaging/fedora/`).
  - **Windows:** PyInstaller + `pywebview` tek dosyalık `LunaxNote-Windows-x64.exe` (`packaging/windows/`).
  - **Android:** Capacitor hibrit `LunaxNote-Android.apk` (`mobile/` — çevrimdışı 12 soruluk quiz & flashcard, telefondan Gemini/Claude API ile üretim, yerel Wi-Fi `--lan` ile PC Lunax Note bağlantısı).

### v3.4.0 — Kişisel NotebookLM Google Takeout (`.zip`) İçe Aktarıcı & `gcloud` Enterprise API Tespiti (Güncel)
- **Google NotebookLM Takeout (`.zip`) Toplu İçe Aktarıcı (`notebooks.py`, `server.py`):**
  - `POST /api/notebooklm/import-takeout` uç noktası ile 150 MB'a kadar ham ikili veya `Content-Encoding: gzip` sıkıştırılmış Takeout `.zip` arşivleri klasör bazında çalışma defterlerine ayrılır; JSON, Markdown, TXT, HTML, PDF ve Office belgeleri şifre/bozuk arşiv/boyut sınırlarıyla (`file_corrupt`, `file_encrypted`, `archive_too_large`) güvenle işlenir.
- **NotebookLM İçe Aktarma Arayüzü (`static/index.html`, `static/app.js`, `static/style.css`):**
  - 150 MB auto-gzip destekli sürükle-bırak alanı (`#nlmTakeoutDrop`, `#nlmTakeoutBtn`), `notebooklm.google.com` ve `takeout.google.com/settings/takeout/custom/notebooklm` hızlı bağlantıları ile canlı hesap/proje rozeti (`Hesap Bağlı · Enterprise Yok`) eklendi.
- **`gcloud` CLI & Resmi Discovery Engine Uç Noktası (`credentials.py`, `notebooks.py`):**
  - `gcloud` CLI varlığı ve aktif hesap/proje algılaması eklendi; `global-discoveryengine.googleapis.com/v1alpha/.../locations/global/notebooks:listRecentlyViewed` uç noktası (`recentlyViewedNotebooks`) ile Enterprise erişimi kapalı kişisel projeler `enterprise_blocked: true` ve net Türkçe yönlendirmeyle raporlanır.
- **Paket:** `dist/lunax-note-3.4.0-1.fc45.noarch.rpm`.

### v3.3.1 — Dürüst Gemini OAuth Algılama & Otomatik Sağlayıcı Devri
- **`providers.py`:** `_auth_status("gemini")` yalnız OAuth dosyası varken `False` döner (API anahtarı veya `GOOGLE_CLOUD_PROJECT(_ID)` gerekir). `call_provider(..., allow_fallback=True)`: belirli motor hazır değilse/başarısızsa kalan hazır motorlar `model=None` ile denenir, sonuç `fallback_from` + `fallback_reason` taşır. `test_provider` devirsiz (`allow_fallback=False`).
- **`notebooks.py`, `generate_exam_pack`, `ask_ai_coach`:** dönüşlere `fallback_from` / `fallback_reason` eklendi.
- **`static/app.js`:** `healStaleProvider()` bayat `kodlab.provider` tercihini `auto`'ya çevirir; durum noktası seçili motorun gerçek durumunu gösterir; 7 üretim akışında `notifyFallback()` bilgilendirme toast'ı.
- **Paket:** `dist/lunax-note-3.3.1-1.fc45.noarch.rpm`.

### v3.3.0 — Leitner/SRS Bilgi Kartları, Kısmi Telafi Oturumları, `.lunax.zip` AST Güvenlik Onayı & Çevrimdışı QR
- **Leitner / SRS 5 Kutulu Aralıklı Tekrar (`notebooks.py`, `static/app.js`):**
  - Bilgi kartlarına 5 kutulu aralıklı tekrar takibi (`box`, `reviews`, `due_at`, `reset_srs`), **Bugün (`due`)** filtresi (`#nbFcFilters`) ve defter özetlerinde `due_count` sayacı eklendi.
- **Kısmi Oturumlar & Analiz Telafi Akışı (`server.py`, `static/app.js`):**
  - Paket kartından ve sonuç ekranından (`#resRetryFlaggedBtn`) **"İşaretlileri Çöz"** kısmi oturum modu eklendi.
  - Analiz görünümüne `primary_weak_pack_id` ve `primary_weak_question_ids` üzerinden tek tıkla **"Zayıf Soruları Hemen Çöz"** (`#analyticsPracticeWeakBtn`) ve otomatik taslaklı AI telafi testi akışı eklendi.
- **Haricî `.lunax.zip` Kod Güvenlik Onayı (`server.py`, `static/app.js`):**
  - Kod çalıştıran haricî paketler için bilgilendirici AST risk taraması (`risky_calls`, `warnings[0].code == "runs_code"`) ve kullanıcı onayı (`#importConfirmModal`, `POST /api/import/bundle?confirm=1`) zorunlu hâle getirildi.
- **Çevrimdışı LAN QR Eşleştirme (`static/vendor/qrcode.js`, `static/app.js`):**
  - MIT lisanslı çevrimdışı QR kod kütüphanesi ile LAN eşleştirme bağlantısı yerel SVG QR olarak gösterilir.
- **Sağlayıcı, Doğrulama Kapısı & Ayrıştırıcı İyileştirmeleri (`providers.py`, `server.py`, `credentials.py`):**
  - `agy` öncelik sırası ve `--model` / `--disable-slash-commands` bayrak desteği eklendi.
  - LLM kod sorularında negatif `starter_code` kontrolü (boş başlangıç kodunun testten geçmesini reddetme), `ast.Assert` zorunluluğu ve `question_mode` doğrulama kapısı eklendi.
  - PPTX ayrıştırıcısı `_rels` üzerinden slayt konuşmacı notlarını (`notesSlides`) çıkarır; `gcloud` sorguları 30 sn önbelleklenir.
- **Paket:** `dist/lunax-note-3.3.0-1.fc45.noarch.rpm`.

### v3.2.0 — Derin Debug & Sertleştirme: Native GTK4/Windows, Host/Port-Sıkı Güvenlik, `#token=` LAN, Idempotent Pomodoro & Flashcard UX
- **Masaüstü Native Kabuklar:**
  - **Fedora (`kodlab_desktop.py`):** GTK4 / WebKit6 native dosya kaydetme diyaloğu (`Gtk.FileDialog`) ve `Adw.ToastOverlay` bildirimleri eklendi.
  - **Windows (`packaging/windows/kodlab_win.py`, `runner.py`):** PyInstaller frozen `.exe` içinde izole kod yürütme harness'ı ve WebView2 `ALLOW_DOWNLOADS` indirme desteği düzeltildi.
- **Güvenlik & Ağ Sertleştirmesi (`server.py`, `notebooks.py`):**
  - `Host` başlığı doğrulaması (`host_not_allowed`), port-sıkı `Origin` allowlist (`origin_not_allowed`), dinamik `lan_ips` tazelemesi ve defter URL kazıyıcısı için SSRF koruması (`url_blocked`) eklendi.
  - `#token=` hash tabanlı LAN eşleştirme bağlantısı (eski `?token=` uyumlu + `replaceState` temizliği), `401` yanıtında açılan **Erişim Kodu** modalı (`#lanAuthModal`) ve opt-in **"Bu cihazda hatırla"** (`localStorage` + *Unut* düğmesi) eklendi.
- **Çalışma Deneyimi & Arayüz (`static/app.js`, `static/style.css`, `mobile/www/app.js`):**
  - **Pomodoro:** `session_id` tabanlı sunucu tarafı tekilleştirme (`deduplicated`) ve kapalı/uyuyan sekme süre telafisi.
  - **Flashcards:** `Space` tuşu ve filtre düzeltmeleri, `1`/`2`/`3` değerlendirme kısayolları ve deste ustalık özeti.
  - **390px Mobil & A11y:** Dar ekran üst çubuk düzeni, taşma engelleme ve erişilebilirlik iyileştirmeleri.
- **Ayrıştırıcı & CI Dayanıklılığı (`.github/workflows/release.yml`):**
  - Bozuk ZIP/Office dosyalarında güvenli hata yönetimi (`file_corrupt`) ve `files_count`/`file_count` uyumu.
  - Node 24 uyumlu güncel GitHub Actions sürümleri ve Gradle 429 hız sınırına dirençli yeniden denemeli Android APK derlemesi.
- **Paket:** `dist/lunax-note-3.2.0-1.fc45.noarch.rpm`.

### v3.1.1 — Güvenlik Sertleştirmesi: Origin Allowlist + `--lan` Eşleştirme Token'ı
- **Origin allowlist:** `Access-Control-Allow-Origin: *` kaldırıldı; izinli Origin yankılanır (`Vary: Origin`). Yerel, Capacitor/Ionic WebView ve `--lan` modunda sunucunun kendi LAN IP:port'u dışındaki Origin'ler `/api/*` ve `OPTIONS` için `403`. Origin'siz `Sec-Fetch-Site: cross-site` istekleri `403`.
- **`--lan` token:** `secrets.token_urlsafe(18)` veya `KODLAB_LAN_TOKEN`; loopback dışı istemciler `X-Lunax-Token`/`?token=` olmadan `401` (`hmac.compare_digest`). `/api/health` açık, `auth_required` döner; `/api/network-info` `lan_mode` döner, `lan_token` yalnız loopback'e.
- **İstemciler:** Web (`?token=` → `sessionStorage` → `X-Lunax-Token`, LAN kartında kopyalanabilir token satırı); mobil (`#pcToken`, `kodlab.pcToken`, 401'de Türkçe uyarı, `openPc` `?token=`).
- **Paket:** `dist/lunax-note-3.1.1-1.fc45.noarch.rpm`.

### v3.1.0 — Akıllı Sıkıştırma, Çoklu Belge & Ders, Analiz, Pomodoro ve `.lunax.zip`
- **>20 MB Otomatik Gzip / ZIP + Ghostscript Sıkıştırma (`/api/compress-file`):** Büyük yüklemelerde istemci-sunucu `Content-Encoding: gzip` aktarımı, PDF'ler için `ghostscript` (RPM `Recommends: ghostscript`) tabanlı sıkıştırma ve büyük metin/belgeler için hedef boyut (`target_mb`) altında `.zip` arşivleme + paylaşım akışı (`compressShareBtn`).
- **Genişletilmiş Belge Ayrıştırıcıları (`/api/extract-file`):** Standart Python/PDF/Markdown/Notebook dosyalarına ek olarak `.pptx`, `.docx`, `.odt`, `.odp` ve çoklu dosya içeren `.zip` paketlerinden doğrudan metin çıkarma.
- **Taşınabilir `.lunax.zip` Dışa / İçe Aktarma:** Sınav paketleri (`/api/export/pack/<id>`) ve çalışma defterleri için `bundle.json` + `.md` içeren `.lunax.zip` dışa aktarma ve tek tıkla içe aktarma (`importBundleBtn`).
- **Çoklu Ders Desteği:** Sadece Python değil, genel dersler için çoklu konu ve soru üretimi.
- **Analiz Görünümü (`/api/analytics`, `navAnalyticsBtn`):** Çalışma serisi (`streak_days`), günlük (`today`) ve genel (`totals`) özetler, son 7 günlük aktivite (`last_7_days`), konu dağılımı (`topics`) ve zayıf konular (`weak_topics`).
- **Pomodoro Odak Sayacı (`pomodoroPill`):** Arayüze gömülü odaklanma ve mola zamanlayıcısı.
- **3 Seviyeli Bilgi Kartları (Flashcards):** 3 aşamalı ustalık değerlendirmesi ile tekrar odaklı çalışma akışı.

---

## v4+ Vizyon & Yol Haritası (Planlanan — Henüz Başlanmadı)

1. **Genel Ders & Sınav Desteği (Matematik, Fen, Tarih, Sözel):**
   - Matematik/Fizik/Kimya formülleri için çevrimdışı LaTeX/KaTeX render, adım adım çözüm gösterimi ve şema/grafik soruları.
2. **Ders Analizi (Konu Hakimiyeti):**
   - Her ders ve konu başlığı altında doğruluk yüzdesi, zayıf/güçlü konular ısı haritası ve aralıklı tekrar (spaced repetition) kuyruğu.
3. **Deneme Sınavı Analizi:**
   - Çok dersli/gerçek süreli deneme karneleri; Net, Doğru/Yanlış/Boş oranları, soru başı süre analizi ve geçmiş denemelerle gelişim grafiği.
4. **Canlı Akış (Streaming) & Çevrimdışı Senkronizasyon:**
   - Üretim sırasında anlık akış gösterimi, telefon ↔ PC arasında kablosuz ilerleme/defter eşitleme.
