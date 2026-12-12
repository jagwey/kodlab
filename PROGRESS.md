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

### v3.0.0 — Lunax Note: NotebookLM Çalışma Defteri, Doğrudan API'ler & Üçlü Release (Güncel)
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
