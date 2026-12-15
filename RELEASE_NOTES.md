CADGen — referans BricsCAD projesinden öğrenip mimari projeye **7 ayrı disiplin çizimi** (priz, data, yangın, anons, aydınlatma, CCTV, zayıf akım) üreten bağımsız masaüstü programı. BricsCAD gerekmez; çıktı DWG (ODA File Converter kuruluysa) veya DXF.

## İndir — işletim sistemine göre

| İşletim sistemi | Dosya | Nasıl açılır |
|---|---|---|
| **Windows** | **CADGen.exe** | Çift tık. Klasör gerektirmez, tek dosya. |
| **Windows** (otomasyon) | CADGen-CLI.exe | Komut satırı: `CADGen-CLI.exe --reference ref.dwg --architecture mimari.dwg --output cikti/` |
| **macOS** | CADGen-macOS.tar.gz | Zipten çıkar → `CADGen.app` ile `CADGen-CLI` aynı klasörde. |

### macOS kurulumu (kod imzası olmadığı için 2 adım)

Çıkan uyarıyı şöyle geçersiniz:

1. `CADGen-macOS.tar.gz` dosyasına **sağ tık → Aç** (Finder'da "açılamadı" derse tekrar sağ tık → Aç).
2. Çalışmazsa Terminal'de:
   ```bash
   cd ~/Downloads        # tar'i cikardiginiz klasor
   xattr -dr com.apple.quarantine CADGen.app
   open CADGen.app
   ```
   (Bu, imzasız indirme uyarısını kaldırır; programın kendisi değişmez.)

## İki sürüm arasındaki fark

- **Grafik sürüm** (`CADGen.exe` / `CADGen.app`): dosya seç → **Çalıştır**'a bas. **Bunu kullanın.**
- **CLI** (komut satırı): aynı motorun script/otomasyon hâli; günlük kullanımda gerekmez.

## Bu sürümde

- Tek dosya Windows exe + macOS `.app` paketi
- numpy dahil — "No module named numpy" hatası düzeltildi
- 7 ayrı disiplin çıktısı: yerleşim + bağlantı hatları + numaralandırma + malzeme listesi
- Referanstan katman/sembol/oda-adedi öğrenme + düzenlenebilir `rules_learned.json`

## Not

DWG çıktısı için (opsiyonel) ücretsiz ODA File Converter kurulu olmalı; kurulu değilse çıktı otomatik DXF olur.
