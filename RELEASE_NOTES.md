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

## DWG için ek program gerekir (DXF gerektirmez)

- **DXF** girdi: ek program yok, anında çalışır — önerilen yol.
- **DWG** girdi: DWG tescilli olduğundan ücretsiz **ODA File Converter** gerekir
  (otomatik aranır, kurulu sürümler bulunur). Yoksa program bunu söyler.
- **En kesin yol:** DWG'yi BricsCAD'te açıp **DXF** kaydedin (File > Save As > DXF).
- Çıktı: ODA kuruluysa `.dwg`, değilse `.dxf` üretilir (ekranda belirtilir).

## Türkiye mevzuatı + yeni arayüz

- **Yeni arayüz:** sekmeler — 📁 Girdiler, ⚙️ Kurallar, ▶️ Çalıştır, 📖 Talimatlar
- **Talimatlar sekmesi:** her disiplin için Türkiye mevzuatı kılavuzu
  (ETY, Yangın Yönetmeliği 2007/2028, TS EN 54, TS EN 50173, TS EN 62676)
- **Kurallar sekmesi:** disiplin bazlı kilit kurallar + JSON düzenleyici
- **Çıktıya "Uygulama Notları"** bloğu eklenir
- Performans: uzamsal indeks sayesinde büyük projelerde öğrenme saniyeler içinde

## Bu sürümde

- Tek dosya Windows exe + macOS `.app` paketi
- numpy dahil — "No module named numpy" hatası düzeltildi
- 7 ayrı disiplin çıktısı: yerleşim + bağlantı hatları + numaralandırma + malzeme listesi
- Referanstan katman/sembol/oda-adedi öğrenme + düzenlenebilir `rules_learned.json`

## Not

DWG çıktısı için (opsiyonel) ücretsiz ODA File Converter kurulu olmalı; kurulu değilse çıktı otomatik DXF olur.
