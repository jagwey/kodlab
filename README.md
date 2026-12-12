# KodLab

**Yerel, sıfır API anahtarlı Red Moon Python Sınav IDE & AI Test Üretici.**

KodLab, tarayıcıda çalışan yerel bir Python çalışma ve sınav ortamıdır. Haricî bir API anahtarına veya ek ücrete ihtiyaç duymadan bilgisayarınızda zaten oturum açtığınız **Claude Code (`claude`)**, **Gemini CLI (`gemini`)**, **OpenAI Codex (`codex`)**, **Google Antigravity (`agy`)** veya tanımlayacağınız **özel bir CLI** üzerinden yeni sınav paketleri üretir ve kodunuza anlık koçluk verir.

![KodLab Red Moon IDE](docs/preview.png)

---

## Öne Çıkan Özellikler

- **28 Yerleşik Python Sınav Sorusu (3 Aşama):**
  - **Aşama 1 (`builtin_01_temeller`):** Temeller, String & Veri Yapıları — 10 soru, 40 dk
  - **Aşama 2 (`builtin_02_kontrol_fonksiyon`):** Koşullar, Döngüler & Fonksiyonlar — 10 soru, 45 dk
  - **Aşama 3 (`builtin_03_deneme_sinavi`):** Gerçek Python Deneme Sınavı (100p) — 8 soru, 50 dk
- **İzole Test Çalıştırıcı (`runner.py`):** Kodunuz ayrı bir Python alt sürecinde, zaman aşımı (timeout) korumasıyla çalışır; test sonuçları ve `AssertionError`, `NameError`, `TypeError`, `RecursionError` gibi hatalar anlaşılır Türkçe açıklamalarla raporlanır.
- **Sınav Modu (Zamanlayıcı & AA–FF Notlandırma):** Gerçek sınav baskısını simüle eden geri sayım sayacı, puan hesabı ve dönem sonu **AA–FF** harf notu karnesi.
- **AI Koç (API Anahtarsız):** Mevcut yerel CLI oturumunuzla çalışan akıllı eğitmen; çözümünüzdeki mantık hatalarını yakalar, ipucu verir ve takıldığınız yerde yönlendirir.
- **PDF & Ders Notu Sürükle-Bırak Test Üretici:** Ders notlarınızı, `.pdf`, `.txt` veya `.md` dosyalarınızı sürükleyip bırakarak konunuza özel, testleri doğrulanmış yeni Python soru paketleri (`packs/custom_*.json`) oluşturabilirsiniz.
- **Red Moon Arayüzü & Yerel Öncelikli Mimari:** Göz yormayan koyu kırmızı-obsidyen tema, sıfır bulut bağımlılığı ve tüm ilerlemenizin yerel olarak `data/progress.json` içinde saklanması.

---

## Hızlı Başlangıç

### Gereksinimler

- **Python 3.10+** (yalnızca standart kütüphane yeterlidir; ek `pip` kurulumu gerekmez)
- *(İsteğe bağlı — AI Test Üretici ve AI Koç için)* Aşağıdaki yerel CLI araçlarından en az biri:
  - `claude` (Claude Code CLI — giriş: `claude`)
  - `gemini` (Gemini CLI — giriş: `gemini`)
  - `codex` (OpenAI Codex CLI — giriş: `codex login`)
  - `agy` (Google Antigravity CLI — giriş: `agy`)
  - veya arayüzden tanımlanan özel CLI komutu

### 1. Doğrudan Çalıştırma

```bash
./start_kodlab.sh
```

Sunucu varsayılan olarak `http://127.0.0.1:8765` adresinde başlar ve tarayıcınızda otomatik açılır.

### 2. Masaüstü Uygulaması & Arka Plan Servisi Kurulumu (Linux)

KodLab'ı uygulama menüsüne **Red Moon** ikonuyla eklemek ve `systemd --user` servisi olarak otomatik başlatmak için:

```bash
./install_desktop.sh
```

Bu betik şunları otomatik yapar:
1. `static/icon.svg` dosyasını `~/.local/share/icons/hicolor/scalable/apps/kodlab.svg` konumuna kopyalar.
2. `~/.config/systemd/user/kodlab.service` servisini kurar, etkinleştirir ve başlatır (`fnm`, `pnpm` ve `~/.local/bin` yollarını da `PATH` içine ekler).
3. `~/.local/share/applications/kodlab.desktop` başlatıcısını oluşturur; uygulama menüsünden **KodLab** aratarak tek tıkla açabilirsiniz.

---

## Klavye Kısayolları

| Kısayol | İşlev |
| --- | --- |
| `Ctrl + Enter` | Kodu tüm birim testlerine karşı çalıştır ve doğrula |
| `Shift + Enter` | Kodu serbest modda hızlıca çalıştır (çıktıyı gör) |
| `Tab` | Seçili satırlara veya imlece 4 boşluk girinti ekle |
| `Shift + Tab` | Seçili satırlardan veya mevcut satırdan girintiyi geri al |

---

## Mimari & Dosya Yapısı

| Dosya / Dizin | Sorumluluk |
| --- | --- |
| `server.py` | Yerel HTTP API ve statik dosya sunucusu (`127.0.0.1:8765`), ilerleme kaydı ve sınav yönetimi |
| `runner.py` | İzole alt süreçte Python kod yürütücü, test koşucu ve Türkçe hata biçimlendirici |
| `providers.py` | Çoklu yerel AI CLI motoru (`claude`, `gemini`, `codex`, `agy`, özel komut) — soru üretimi & AI Koç |
| `seed_exam_packs.py` | 28 yerleşik sınav sorusunu `packs/builtin_*.json` olarak üreten ve çözümleri doğrulayan tohum betiği |
| `start_kodlab.sh` | Tek komutla yerel sunucuyu başlatıp tarayıcıyı açan başlatıcı betik |
| `install_desktop.sh` | Red Moon SVG ikonu, `systemd --user` servisi ve `.desktop` kısayolu kurulum betiği |
| `static/index.html` | KodLab tek sayfa Web IDE iskeleti |
| `static/style.css` | Red Moon koyu tema tasarım sistemi ve duyarlı yerleşim |
| `static/app.js` | Editör kısayolları, test görünümü, Sınav Modu zamanlayıcı/notlandırma, PDF sürükle-bırak ve AI Koç istemcisi |
| `static/icon.svg` | 512×512 vektörel Red Moon uygulama ikonu |
| `packs/builtin_*.json` | Depo ile birlikte gelen 3 yerleşik Python sınav paketi (Git tarafından izlenir) |
| `packs/custom_*.json` | AI Test Üretici ile oluşturulan kişisel sınav paketleri (`.gitignore` ile hariç tutulur) |
| `data/progress.json` | Yerel kullanıcı ilerlemesi, kod taslakları ve sınav geçmişi (`.gitignore` ile hariç tutulur) |

---

## Lisans

Bu proje **MIT Lisansı** altında sunulmaktadır. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.
