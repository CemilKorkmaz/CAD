CADGen — referans BricsCAD projesinden öğrenip mimari projeye **7 ayrı disiplin çizimi** (priz, data, yangın, anons, aydınlatma, CCTV, zayıf akım) üreten bağımsız masaüstü programı. BricsCAD gerekmez; çıktı DWG (ODA File Converter kuruluysa) veya DXF.

## İndir — işletim sistemine göre

| İşletim sistemi | Dosya | Nasıl açılır |
|---|---|---|
| **Windows** | **CADGen-Windows.exe** | Çift tık. Klasör gerektirmez, tek dosya. |
| **Windows** (otomasyon) | CADGen-Windows-CLI.exe | Komut satırı: `CADGen-Windows-CLI.exe --reference ref.dwg --architecture mimari.dwg --output cikti/` |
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

- **Grafik sürüm** (`CADGen-Windows.exe` / `CADGen.app`): dosya seç → **Çalıştır**'a bas. **Bunu kullanın.**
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

## Gerçek Revit/AAC projeleriyle kalibrasyon

Depoda örnek olarak yüklenen 4 DWG + 1 DXF kat planı üzerinde denendi
(18,6 MB'lık DXF: 3.733 varlık, 57 katman, 31 oda, mm koordinat, `$INSUNITS=0`):

- **Birim tespiti:** `$INSUNITS=0` olsa bile koordinat boyutundan mm kararı
  verilir; kablo uzunlukları metre olarak raporlanır.
- **Ölçekli yerleştirme:** priz/anahtar/sembol/masa boyutları cizim birimine
  çevrilir; mm planında semboller 1000 ile ölçeklenir, prizler duvarın 15 cm
  içine yerleşir.
- **İngilizce/AAC adları:** `bedroom_en`, `bath_en`, `kitchen_en`, `living_en`,
  `office_en`, `corridor_en`, `wc_en`, `stair_en` … Türkçe oda tiplerine
  eşlenir.
- **Performans:** 7 disiplin çıktısı ~20 saniye (düzeltmeden önce ~5 dk ve
  yangın/CCTV disiplinlerinde bellek taşması vardı).
- 20 test (birim/ölçek + mm uçtan uca dahil) geçer.

## Gerçek projede bulunan 3 kök sorun

18,6 MB'lık Revit/AAC kat planı (3.733 varlık, 85 oda, `$INSUNITS=0`) üzerinde:

1. **Birim:** koordinatlar **santimetre**ydi, program mm sanıyordu. Artık oda
   alan etiketi (`m²`) ile kapalı çokgen alanı karşılaştırılır; duvar/kapı
   ölçülerine göre skor da yapılır.
2. **Oda algılama:** program her kapalı kareyi odaya çeviriyordu. Artık oda adı
   doğrudan projedeki `mahal` (Revit *Space*) blok niteliğinden okunur; etiketsiz
   çokgenler, `trace_*`/`area` boşlukları, `TAVANDA DELİK`/`… İZİ` gibi etiketler
   oda sayılmaz. 67 gerçek oda bulunuyor.
3. **Yerleşim:** cihazlar artık **kapı açıklıklarının 30 cm ötesine** ve
   **kolonların dışına** konur; %97-100 oda sınırı içinde kalıyor.

Ayrıca:

- **Sembol kütüphanesi** (`--symbols semboller.dwg`): cihazlar kendi
  `CAD_PRIZ` gibi yer tutucular yerine kütephane bloklarıyla çizilir; eşleşme
  blok adından, ölçek ise blok/gerçek boy karşılaştırmasından kendiliğinden.
- Türkçe karakter düzeltmesi: `KORİDOR`, `OFİS`, `ELEKTRİK ODASI` artık doğru
  tipleşiyor.
- 28 test geçer.

## Bu sürümde

- Tek dosya Windows exe + macOS `.app` paketi
- numpy dahil — "No module named numpy" hatası düzeltildi
- 7 ayrı disiplin çıktısı: yerleşim + bağlantı hatları + numaralandırma + malzeme listesi
- Referanstan katman/sembol/oda-adedi öğrenme + düzenlenebilir `rules_learned.json`

## Not

DWG çıktısı için (opsiyonel) ücretsiz ODA File Converter kurulu olmalı; kurulu değilse çıktı otomatik DXF olur.
