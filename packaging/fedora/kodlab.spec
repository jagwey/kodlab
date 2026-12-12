Name:           kodlab
Version:        3.0.0
Release:        1%{?dist}
Summary:        KodLab — Yerel AI Destekli Test Stüdyosu ve Python Sınav IDE

License:        MIT
URL:            https://github.com/jagwey/kodlab
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

Requires:       python3 >= 3.10
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       webkitgtk6.0
Requires:       poppler-utils

%description
KodLab, tamamen yerel çalışan, yapay zekâ destekli test stüdyosu ve
interaktif Python sınav IDE uygulamasıdır. GTK4, Libadwaita ve WebKit6
tabanlı yerel Fedora masaüstü penceresi ve yerel HTTP arka ucu ile gelir.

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

cat > %{buildroot}%{_bindir}/kodlab << 'EOF'
#!/usr/bin/bash
exec /usr/bin/python3 /usr/share/kodlab/kodlab_desktop.py "$@"
EOF
chmod 0755 %{buildroot}%{_bindir}/kodlab

cat > %{buildroot}%{_bindir}/kodlab-server << 'EOF'
#!/usr/bin/bash
exec /usr/bin/python3 /usr/share/kodlab/server.py "$@"
EOF
chmod 0755 %{buildroot}%{_bindir}/kodlab-server

# Desktop entry
install -d -m 0755 %{buildroot}%{_datadir}/applications
cat > %{buildroot}%{_datadir}/applications/kodlab.desktop << 'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=KodLab
GenericName=Python Sınav IDE & AI Test Stüdyosu
Comment=Yerel AI Destekli Test Stüdyosu ve Python Sınav IDE
Icon=kodlab
Exec=kodlab
Terminal=false
Categories=Development;Education;IDE;
Keywords=python;exam;quiz;ide;ai;kodlab;
StartupNotify=true
StartupWMClass=io.github.jagwey.KodLab
EOF

# Hicolor SVG icon
install -D -m 0644 static/icon.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/kodlab.svg

# Systemd user service unit
install -d -m 0755 %{buildroot}%{_userunitdir}
cat > %{buildroot}%{_userunitdir}/kodlab.service << 'EOF'
[Unit]
Description=KodLab — Yerel AI Destekli Test Stüdyosu ve Python Sınav IDE
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /usr/share/kodlab/server.py --port 8765
Restart=on-failure
RestartSec=2
Environment=PYTHONUNBUFFERED=1
Environment="PATH=%h/.local/bin:%h/.local/share/pnpm:/usr/local/bin:/usr/bin:/bin"

[Install]
WantedBy=default.target
EOF

%files
%license LICENSE
%doc README.md
%{_datadir}/%{name}/
%{_bindir}/kodlab
%{_bindir}/kodlab-server
%{_datadir}/applications/kodlab.desktop
%{_datadir}/icons/hicolor/scalable/apps/kodlab.svg
%{_userunitdir}/kodlab.service

%changelog
* Sat Dec 12 2026 Jagwey <jagwey@users.noreply.github.com> - 3.0.0-1
- KodLab 3.0.0 Fedora GTK4 + Libadwaita + WebKit6 native desktop RPM release
