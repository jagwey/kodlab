Name:           lunax-note
Version:        3.4.0
Release:        1%{?dist}
Summary:        Lunax Note — Yerel AI Çalışma Defteri, Test Stüdyosu ve Python IDE

License:        MIT
URL:            https://github.com/jagwey/kodlab
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

BuildRequires:  systemd-rpm-macros
Requires:       python3 >= 3.10
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       webkitgtk6.0
Requires:       poppler-utils
Requires:       hicolor-icon-theme
Recommends:     ghostscript
Recommends:     adwaita-icon-theme

%description
Lunax Note, tamamen yerel çalışan NotebookLM tarzı çalışma defteri, yapay zekâ
destekli test stüdyosu ve interaktif Python sınav IDE uygulamasıdır. GTK4,
Libadwaita ve WebKit6 tabanlı yerel Fedora masaüstü penceresi ve yerel HTTP arka
ucu ile gelir.

%prep
%setup -q

%build
# Pure Python + static web assets; no compilation step required.

%install
rm -rf %{buildroot}

# Application payload in /usr/share/kodlab
install -d -m 0755 %{buildroot}%{_datadir}/%{name}
install -d -m 0755 %{buildroot}%{_datadir}/%{name}/static
install -d -m 0755 %{buildroot}%{_datadir}/%{name}/packs

install -m 0755 server.py %{buildroot}%{_datadir}/%{name}/server.py
install -m 0755 kodlab_desktop.py %{buildroot}%{_datadir}/%{name}/kodlab_desktop.py
install -m 0644 runner.py %{buildroot}%{_datadir}/%{name}/runner.py
install -m 0644 providers.py %{buildroot}%{_datadir}/%{name}/providers.py
install -m 0644 credentials.py %{buildroot}%{_datadir}/%{name}/credentials.py
install -m 0644 notebooks.py %{buildroot}%{_datadir}/%{name}/notebooks.py
install -m 0644 seed_exam_packs.py %{buildroot}%{_datadir}/%{name}/seed_exam_packs.py

cp -a static/. %{buildroot}%{_datadir}/%{name}/static/
install -m 0644 packs/builtin_*.json %{buildroot}%{_datadir}/%{name}/packs/
install -m 0644 README.md %{buildroot}%{_datadir}/%{name}/README.md
install -m 0644 LICENSE %{buildroot}%{_datadir}/%{name}/LICENSE

# Wrapper executables in /usr/bin
install -d -m 0755 %{buildroot}%{_bindir}

cat > %{buildroot}%{_bindir}/lunax-note << 'EOF'
#!/usr/bin/bash
exec /usr/bin/python3 /usr/share/lunax-note/kodlab_desktop.py "$@"
EOF
chmod 0755 %{buildroot}%{_bindir}/lunax-note

cat > %{buildroot}%{_bindir}/lunax-note-server << 'EOF'
#!/usr/bin/bash
exec /usr/bin/python3 /usr/share/lunax-note/server.py "$@"
EOF
chmod 0755 %{buildroot}%{_bindir}/lunax-note-server

# Desktop entry
install -d -m 0755 %{buildroot}%{_datadir}/applications
cat > %{buildroot}%{_datadir}/applications/lunax-note.desktop << 'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=Lunax Note
GenericName=AI Çalışma Defteri & Sınav Stüdyosu
Comment=Yerel AI Çalışma Defteri, Test Stüdyosu ve Python Sınav IDE
Icon=lunax-note
Exec=lunax-note
Terminal=false
Categories=Development;Education;IDE;
Keywords=python;notebook;quiz;ide;ai;lunax;note;
StartupNotify=true
StartupWMClass=io.github.jagwey.LunaxNote
EOF

# Hicolor SVG icon
install -D -m 0644 static/icon.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/lunax-note.svg

# Systemd user service unit
install -d -m 0755 %{buildroot}%{_userunitdir}
cat > %{buildroot}%{_userunitdir}/lunax-note.service << 'EOF'
[Unit]
Description=Lunax Note — Yerel AI Çalışma Defteri & Test Stüdyosu
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /usr/share/lunax-note/server.py --port 8765
Restart=on-failure
RestartSec=2
Environment=PYTHONUNBUFFERED=1
Environment="PATH=%h/.local/bin:%h/.local/share/pnpm:/usr/local/bin:/usr/bin:/bin"

[Install]
WantedBy=default.target
EOF

%post
%systemd_user_post lunax-note.service

%preun
%systemd_user_preun lunax-note.service

%postun
%systemd_user_postun_with_restart lunax-note.service

%files
%license LICENSE
%doc README.md
%{_datadir}/%{name}/
%{_bindir}/lunax-note
%{_bindir}/lunax-note-server
%{_datadir}/applications/lunax-note.desktop
%{_datadir}/icons/hicolor/scalable/apps/lunax-note.svg
%{_userunitdir}/lunax-note.service

%changelog
* Sun Dec 13 2026 Jagwey <jagwey@users.noreply.github.com> - 3.4.0-1
- Google NotebookLM Takeout (.zip) toplu içe aktarıcı (/api/notebooklm/import-takeout): klasör bazlı defter oluşturma, JSON/Markdown/belge çıkarımı ve arşiv güvenlik sınırları
- Kişisel NotebookLM arayüzü: 150 MB'a kadar otomatik gzip destekli sürükle-bırak alanı, notebooklm.google.com ve takeout.google.com hızlı bağlantıları
- Google Cloud & Enterprise tespiti: gcloud CLI hesap/proje algılama, resmi global-discoveryengine :listRecentlyViewed uç noktası ve net Türkçe Enterprise API rehberliği

* Sun Dec 13 2026 Jagwey <jagwey@users.noreply.github.com> - 3.3.1-1
- Gemini CLI: bireysel OAuth artık hazır sayılmıyor; API anahtarı veya GOOGLE_CLOUD_PROJECT gerekiyor
- Otomatik sağlayıcı devri: seçili motor hazır değilse ya da başarısız olursa hazır olan diğer motorla üretim sürüyor
- Arayüz: bayat sağlayıcı tercihi kendiliğinden Otomatik'e dönüyor, motor geçişi bildirim olarak gösteriliyor

* Sun Dec 13 2026 Jagwey <jagwey@users.noreply.github.com> - 3.3.0-1
- Bilgi Kartları (SRS): 5 kutulu Leitner aralıklı tekrar sistemi, Bugün (due) filtresi ve defter due_count sayacı
- Kısmi Oturum & Telafi: Paket kartı ve sonuç ekranından "İşaretlileri Çöz", Analiz ekranından tek tıkla "Zayıf Soruları Hemen Çöz" + otomatik taslaklı AI telafi akışı
- Güvenlik: Haricî .lunax.zip paketleri için kod çalıştırma güvenlik onay modalı ve bilgilendirici AST risk taraması
- LAN Eşleştirme: Çevrimdışı MIT lisanslı QR kod oluşturucu (static/vendor/qrcode.js) ile tek taramada eşleştirme
- AI & Sağlayıcılar: agy öncelik sırası ve --model/--disable-slash-commands desteği, negatif starter_code + ast.Assert + question_mode LLM doğrulama kapısı
- Ayrıştırıcı & Performans: PPTX _rels üzerinden konuşmacı notu çıkarımı ve gcloud token/durum için 30 sn önbellek

* Sun Dec 13 2026 Jagwey <jagwey@users.noreply.github.com> - 3.2.0-1
- Masaüstü (Fedora): GTK4/WebKit6 native dosya kaydetme diyaloğu ve Adw.ToastOverlay bildirimleri
- Masaüstü (Windows): Frozen PyInstaller EXE runner harness ve WebView2 ALLOW_DOWNLOADS düzeltmesi
- Güvenlik: Host başlığı doğrulaması, port-sıkı Origin allowlist, dinamik LAN IP listesi ve URL SSRF koruması
- LAN Eşleştirme: #token= paylaşım bağlantısı, 401 Erişim Kodu modalı ve opt-in "Bu cihazda hatırla" (+ Unut)
- Çalışma & UX: Pomodoro session_id tekilleştirme + kapalı sekme telafisi, Flashcard Space/filtre düzeltmeleri + 1/2/3 kısayolları + deste özeti, 390px mobil topbar/a11y
- Altyapı & CI: Dayanıklı ZIP/Office ayrıştırıcı, Node 22/24 uyumu ve Gradle 429 dirençli release boru hattı

* Sat Dec 12 2026 Jagwey <jagwey@users.noreply.github.com> - 3.1.1-1
- Güvenlik: CORS "*" kaldırıldı; yalnız yerel/WebView Origin'lerine izin verilir
- Güvenlik: izin verilmeyen Origin ve çapraz site API istekleri 403 ile reddedilir
- Güvenlik: --lan modunda diğer cihazlar için X-Lunax-Token eşleştirme token'ı zorunlu
- Mobil: PC bağlantısına LAN Eşleştirme Token'ı alanı eklendi

* Sat Dec 12 2026 Jagwey <jagwey@users.noreply.github.com> - 3.1.0-1
- >20 MB otomatik gzip/ZIP ve Ghostscript sıkıştırma (/api/compress-file)
- .pptx, .docx, .odt, .odp ve .zip dosya ayrıştırıcıları
- .lunax.zip paket ve çalışma defteri dışa/içe aktarma
- Çoklu ders desteği, Pomodoro sayacı, Analiz görünümü (/api/analytics) ve 3 seviyeli flashcard

* Sat Dec 12 2026 Jagwey <jagwey@users.noreply.github.com> - 3.0.0-1
- Lunax Note 3.0.0 Fedora GTK4 + Libadwaita + WebKit6 native desktop RPM release
