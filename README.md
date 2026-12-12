# KodLab

**Yerel, sıfır API anahtarlı Red Moon Test Stüdyosu — Çoktan Seçmeli, Kod Yazmalı & Karışık Sınav Platformu.**

KodLab, tarayıcıda tamamen yerel çalışan modern bir test hazırlama ve sınav çalışma stüdyosudur. Haricî bir API anahtarına ihtiyaç duymadan bilgisayarınızda zaten oturum açtığınız **Claude Code (`claude`)**, **Gemini CLI (`gemini`)**, **OpenAI Codex (`codex`)**, **Google Antigravity (`agy`)** veya **özel bir CLI** üzerinden ders notlarınızı/PDF'lerinizi saniyeler içinde **Çoktan Seçmeli**, **Kod Yazmalı** ya da **Karışık** sınavlara dönüştürür ve adım adım soru-soru çözdürür.

![KodLab v2 Test Stüdyosu](docs/preview.png)

---

## Öne Çıkan Özellikler (v2.0)

- **Test Stüdyosu (Notunu At → Test Hazırla):**
  - `.pdf`, `.py`, `.md`, `.txt`, `.ipynb` dosyalarını sürükle bırak veya doğrudan metin yapıştır; bağlı CLI aracını ve soru tipini (`Çoktan Seçmeli`, `Kod Yazmalı`, `Karışık Sınav`) seçip tek tıkla test başlat.
  - **Çoktan Seçmeli Mod (`mcq`):** Yalnızca yazılım değil her türlü ders notundan 4 şıklı sorular üretir; çıktı tahminli kod bloklarını renklendirir.
  - **Kod Yazmalı Mod (`code`):** Üretilen her Python sorusunun referans çözümünü sunucuda kendi birim testleriyle çalıştırıp doğrulamadan pakete almaz.
- **Sırayla Soru-Soru Test Akışı & Sonuç Analizi:**
  - Numaralı adım çubuğu (`1..N`), geri sayımlı **Sınav Modu**, klavye kısayolları (`1–4`/`A–D`/`Enter` ile şık seçimi; `Ctrl+Enter`/`Shift+Enter` ile kod çalıştırma) ve bitişte **AA–FF** notlu analiz ekranı.
  - Sonuç ekranından tek tıkla **"Sadece Yanlışları Tekrar Çöz"** veya **"Yanlış Konulardan AI Test Üret"** akışları.

![KodLab Çoktan Seçmeli Oynatıcı](docs/preview_quiz.png)

- **40 Yerleşik Python Sınav Sorusu (4 Paket):**
  - **Hızlı Quiz (`builtin_00_hizli_quiz`):** Python Sınav Tuzakları (Çoktan Seçmeli) — **12 şıklı soru**, 15 dk, 100p
  - **Aşama 1 (`builtin_01_temeller`):** Temeller, String & Veri Yapıları — **10 kod sorusu**, 40 dk
  - **Aşama 2 (`builtin_02_kontrol_fonksiyon`):** Koşullar, Döngüler & Fonksiyonlar — **10 kod sorusu**, 45 dk
  - **Aşama 3 (`builtin_03_deneme_sinavi`):** Gerçek Python Deneme Sınavı (100p) — **8 kod sorusu**, 50 dk
- **Çoklu CLI Sağlamlığı & AI Koç:**
  - `Otomatik` modda bir CLI hata/kota döndürürse sonraki hazır CLI'ya geçer; **AI Bağlantıları** penceresinden tek tıkla **Test Et** ve **Terminalde Giriş Aç** sunar.
  - **AI Koç:** Çözümü sızdırmadan Sokratik ipucu (`İpucu Al`), şık açıklaması (`Neden bu şık?`), hata yorumu (`Hatamı Açıkla`) ve kod incelemesi (`Kodumu Yorumla`) verir.

> Gelecek sürüm planları (Matematik/Fen/Genel dersler, Ders Analizi, Deneme Sınavı Analizi ve Fedora paketleme) için [PROGRESS.md](PROGRESS.md) dosyasına bakın.

---

## Hızlı Başlangıç

### Gereksinimler

- **Python 3.10+** (yalnızca standart kütüphane yeterlidir; ek `pip` kurulumu gerekmez)
- *(PDF metni çıkarma için isteğe bağlı)* `poppler-utils` (`pdftotext`)
- *(AI Test Üretici ve AI Koç için)* Yerel CLI araçlarından en az biri (`claude`, `gemini`, `codex`, `agy` veya özel CLI)

### 1. Doğrudan Çalıştırma

```bash
./start_kodlab.sh
```

Sunucu varsayılan olarak `http://127.0.0.1:8765` adresinde başlar ve tarayıcınızda açılır.

### 2. Masaüstü Kısayolu & Arka Plan Servisi (Linux)

```bash
./install_desktop.sh
```

1. `static/icon.svg` dosyasını `~/.local/share/icons/hicolor/scalable/apps/kodlab.svg` konumuna kurar.
2. `~/.config/systemd/user/kodlab.service` servisini etkinleştirip başlatır.
3. `~/.local/share/applications/kodlab.desktop` başlatıcısını oluşturur.

---

## Klavye Kısayolları

| Kısayol | İşlev |
| --- | --- |
| `1`–`4` / `A`–`D` | Çoktan seçmeli sorularda şık seç |
| `Enter` | Şıkkı kontrol et veya sonraki soruya geç |
| `Ctrl + Enter` | Kod sorusunda birim testlerini çalıştır |
| `Shift + Enter` | Serbest konsolda kodu çalıştır |
| `Tab` / `Shift + Tab` | Editörde 4 boşluk girinti ekle / geri al |

---

## Mimari & Dosya Yapısı

| Dosya / Dizin | Sorumluluk |
| --- | --- |
| `server.py` | Yerel HTTP API (`127.0.0.1:8765`), MCQ/Kod değerlendirme, ilerleme ve paket yönetimi |
| `runner.py` | İzole alt süreçte Python kod yürütücü, test koşucu ve Türkçe hata biçimlendirici |
| `providers.py` | Çoklu yerel AI CLI motoru (`claude`, `gemini`, `codex`, `agy`, özel komut) — `mcq`/`code`/`mixed` üretimi, failover & AI Koç |
| `seed_exam_packs.py` | 40 yerleşik soruyu (12 MCQ + 28 Kod) üreten ve doğrulayan tohum betiği |
| `static/` | Çevrimdışı Red Moon Stüdyo, adım adım oynatıcı, Python sözdizimi editörü ve sonuç ekranı |
| `PROGRESS.md` | Tamamlanan kilometre taşları ve v3+ vizyon yol haritası |
| `packs/builtin_*.json` | Depoyla gelen 4 yerleşik sınav paketi |
| `packs/custom_*.json` | Kullanıcı tarafından üretilen paketler (`.gitignore` ile hariç tutulur) |
| `data/progress.json` | Yerel ilerleme kaydı (`.gitignore` ile hariç tutulur) |

---

## Lisans

Bu proje **MIT Lisansı** altında sunulmaktadır. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.
