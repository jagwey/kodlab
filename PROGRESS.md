# KodLab — İlerleme & Gelecek Yol Haritası

## Tamamlanan Sürümler

### v1.0 — Çekirdek Red Moon Web IDE & İzole Test Koşucu
- `runner.py`: Alt süreçte izolasyon, zaman aşımı koruması, Türkçe sözdizimi/çalışma zamanı hata açıklamaları ve serbest konsol.
- `seed_exam_packs.py` (`packs/builtin_01..03`): Ders notlarına göre hazırlanmış **28 kod yazmalı Python sınav sorusu**.
- `providers.py` + `server.py`: API anahtarsız yerel CLI (`claude`, `gemini`, `codex`, `agy`, özel CLI) entegrasyonu, PDF (`pdftotext`) ve `.ipynb`/`.py`/`.md` okuma, ilerleme kaydı ve masaüstü + `systemd --user` servis kurulumu (`install_desktop.sh`).

### v2.0 — Modern Test Stüdyosu & Sırayla Soru-Soru Akışı (Güncel)
- **3 Görünümlü Akış (`static/index.html`, `static/style.css`, `static/app.js`):**
  1. **Test Stüdyosu (Açılış):** Not/PDF sürükle-bırak + hazır ders notları → AI aracı seçimi → Soru tipi seçimi (`Çoktan Seçmeli`, `Kod Yazmalı`, `Karışık Sınav`) → Tek tıkla üretim & otomatik oynatıcıya geçiş + Test Paketlerim filtrelenebilir ızgarası.
  2. **Sırayla Soru-Soru Oynatıcı:** Numaralandırılmış adım çubuğu (`1..N`), Sınav Modu zamanlayıcı, klavye kısayolları (`1-4`/`A-D`/`Enter`, `Ctrl+Enter`, `Shift+Enter`), çoktan seçmeli kartlar (`POST /api/check-mcq`), tam 2 bölmeli Python editörü ve MCQ/Kod AI Koç.
  3. **Sonuç & Analiz Ekranı:** Harf notu (`AA`–`FF`), Doğru/Yanlış/Boş/Süre istatistikleri, soru dökümü, **"Sadece Yanlışları Tekrar Çöz"** ve **"Yanlış Konulardan AI Test Üret"** akışları.
- **Yeni Yerleşik Paket (`builtin_00_hizli_quiz`):** 12 soruluk **Hızlı Quiz: Python Sınav Tuzakları (Çoktan Seçmeli)** paketiyle toplam **40 yerleşik soru**.
- **Çoklu CLI Sağlamlığı:** `auto` modunda hata/kota durumunda bir sonraki hazır CLI'ya otomatik devir, kullanıcı dostu Türkçe hata mesajları ve AI Bağlantıları penceresinde tek tık **"Test Et"** (`POST /api/providers/test`) butonu.
- **Doğrulama:** `40/40` yerleşik soru doğrulaması, canlı `claude` CLI üzerinden ders notundan çoktan seçmeli (OS scheduling) ve karışık (`mcq` + `code`) paket üretimi, MCQ AI Koç ve `1440x900` / `1280x720` başsız Chrome görsel QA (`0` konsol/ağ/taşma hatası).

---

## v3+ Vizyon & Yol Haritası (Planlanan — Henüz Başlanmadı)

> Web sürümü kullanıcı tarafından onaylandıktan sonraki aşamalar:

1. **Genel Ders & Sınav Desteği (Sadece Kod Değil):**
   - **Matematik, Fen Bilimleri (Fizik, Kimya, Biyoloji), Tarih, Coğrafya ve Sözel dersler** için özel soru ve anlatım şablonları.
   - Matematik/Fen formülleri için çevrimdışı LaTeX/KaTeX denklem gösterimi, adım adım çözüm dökümü ve gerekirse grafik/şema destekli sorular.
2. **Ders Analizi (Konu Hakimiyeti):**
   - Her ders ve konu başlığı altında doğruluk yüzdesi, zayıf/güçlü konular haritası ve yanlış yapılan başlıklara göre akıllı tekrar (spaced repetition) kuyruğu.
3. **Deneme Sınavı Analizi:**
   - Çok dersli / gerçek süreli deneme karneleri; Net, Doğru/Yanlış/Boş oranları, soru başına harcanan süre analizi, geçmiş denemelerle gelişim grafiği ve yanlış konulardan otomatik telafi testi üretimi.
4. **Gelişmiş Çoklu AI CLI Katmanı:**
   - Üretim sırasında canlı akış (streaming ilerleme), CLI kota/limit algılama ve otomatik sağlayıcı devri, daha fazla yerel model (`ollama`, `codex`, yeni `gemini-cli`) hazır profili.
5. **Fedora Native Uygulama Paketleme (Web Onayından Sonra):**
   - Web arayüzü ve deneyim onaylandıktan sonra yerel masaüstü penceresi / RPM veya Flatpak uyumlu bağımsız Fedora uygulaması olarak paketleme.
