# CADGen — Otomatik Tesisat Çizim Üretici

CADGen, **bitmiş bir örnek BricsCAD projesini** referans alarak, **başka bir
mimari projeye** (boş plan) uygulanacak **7 ayrı disiplin çizimini** otomatik
üreten bağımsız bir Windows programıdır.

```
Referans proje (DWG/DXF) ──┐
                           ├─► [Kural Öğrenme] ─► [Yerleşim + Rotalama +
Mimari proje (DWG/DXF)  ───┘    (düzenlenebilir JSON)   Numaralandırma + Tablo]
                                                              │
                                                              ▼
                                              priz.dwg  data.dwg  yangin.dwg
                                              anons.dwg  aydinlatma.dwg
                                              cctv.dwg   zayif.dwg
```

Her disiplin çıktısı **tam pakettir**:

- mimari taban (seçili katmanlar) + disiplin katmanları,
- cihaz sembolleri (priz, data, dedektör, çağrı butonu, hoparlör, armatür,
  anahtar, kamera, zayıf akım noktası, pano/rack),
- **bağlantı hatları** (panodan cihaza minimum açıklama ağacı, dik yol),
- **cihaz numaralandırma** (`P01`, `D03`, `YD02`, `H01`, `KM01` …),
- **malzeme/cizim listesi** tablosu (etiket, cihaz, oda, toplam adet, kablo).

## Disiplinler

| Dosya | İçerik |
|---|---|
| `priz.dwg` | Priz yerleşimi (odaya göre adet) + pano + kablolar |
| `data.dwg` | RJ45 data noktaları + rack + kablolar |
| `yangin.dwg` | Duman dedektörü, çağrı butonu, sesli uyarı + FACP |
| `anons.dwg` | Hoparlör yerleşimi (alan bazlı) + amfi |
| `aydinlatma.dwg` | Armatür (alan bazlı) + anahtarlar + pano |
| `cctv.dwg` | Kameralar (köşeler, oda merkezine dönük) + NVR |
| `zayif.dwg` | Zayıf akım noktaları (TV/tel/interkom) + pano |

## Kurulum ve çalıştırma

### 1) Hazır sürüm (önerilen) — Release sayfasından

GitHub sayfasında **Releases** (sağda veya üst menü) → en güncel sürüm →
işletim sisteminize göre indir:

| İşletim sistemi | Dosya | Nasıl açılır |
|---|---|---|
| **Windows** | **CADGen-Windows.exe** | Çift tık. Klasör gerektirmez, tek dosya. |
| **Windows** (otomasyon) | `CADGen-Windows-CLI.exe` | Komut satırı sürümü. |
| **macOS** | `CADGen-macOS.tar.gz` | Zipten çıkar; aşağıdaki 2 adım. |

**macOS kurulumu** (imzasız indirme uyarısı için):

```bash
cd ~/Downloads          # tar'i cikardiginiz klasor
tar -xzf CADGen-macOS.tar.gz
xattr -dr com.apple.quarantine CADGen.app
open CADGen.app
```

Veya `CADGen-macOS.tar.gz` dosyasına Finder'da **sağ tık → Aç**.

Her yeni derleme **otomatik olarak bu sürüme yüklenir** — Actions'e
girmenize gerek yok. Program tek başına çalışır; **BricsCAD gerekmez**.

> **DWG çıktısı için (opsiyonel):** Program, çıktıyı DWG olarak yazmak için
> ücretsiz **ODA File Converter** kullanır. Kurulu değilse çıktı otomatik
> **DXF** olur (BricsCAD'ta DWG'ye dönüştürülebilir). Kurulum:
> <https://www.opendesign.com/guestfiles/oda_file_converter> — indirip
> kurmanız yeterli; program kurulu sürümleri otomatik bulur.
> Girdi dosyalarınız DXF ise hiç gerekmez.

### 2) Kaynaktan (geliştirici)

```bash
pip install -e ".[dev]"
python -m cadgen --reference ornek.dwg --architecture mimari.dwg --output cikti/
# veya GUI:
python -m cadgen --gui
```

### Kendi exe'nizi üretmek

```bash
pip install -e ".[dev]"
pyinstaller cadgen-gui.spec --noconfirm    # dist/CADGen.exe
pyinstaller cadgen-cli.spec --noconfirm    # dist/CADGen-CLI.exe
```

## Kullanım (GUI)

1. **Referans proje** — örnek proje (DWG veya DXF). Buradan katman adları,
   sembol blokları ve "oda tipi → cihaz adedi" dağılımı öğrenilir.
2. **Mimari proje** — çizim yapılacak boş plan.
3. **Çıktı klasörü**.
4. *Kural Tablosunu Düzenle (JSON)* — isterseniz yerleşim kurallarını elle
   belirleyin; öğrenme yine de çalışır ama sizin değeriniz önceliklidir.
5. **Çalıştır** → 7 ayrı dosya üretilir.

## Kural tablosu (rules.json)

Program önce **otomatik öğrenir** (katman adları, sembol blokları, oda tipine
göre cihaz adetleri), öğrendiğini `rules_learned.json` olarak kaydeder. Sonra
bu tablo **sizden gelen kural dosyasıyla birleştirilir**; kendi tablonuzu
kullanmak isterseniz `--no-learn` (CLI) veya öğrenme seçeneğini kapatıp
(GUI) `--rules rules_learned.json` ile çalıştırın.

Kural dosyası şu anahtarlarla çalışır:

- `base_layers` — mimariden çıktıya aktarılacak katmanlar (boş = tüm mimari
  katmanlar),
- `disciplines.<ad>.layers` — cihaz/kablo/pano/yazı katman adları,
- `disciplines.<ad>.panel.room_types` — pano hangi odalara konur,
- `disciplines.<ad>.devices[].mode` — `wall` (duvara yapışık) veya `ceiling`
  (tavan, alan bazlı),
- `disciplines.<ad>.devices[].count_by_room` — oda tipine göre adet,
- `disciplines.<ad>.devices[].count_by_area_m2` — metrekareye göre adet
  (armatür, hoparlör),
- `disciplines.<ad>.devices[].numbering` — etiket şablonu (`P{n:02d}`).

Öğrenilen tablo çıktı klasöründe `rules_learned.json` olarak da kaydedilir;
bir sonraki çalıştırmada `--rules rules_learned.json` ile kullanılabilir.

## Oda algılama (mahal blokları + katman filtresi)

Odalar iki kaynaktan tespit edilir:

1. **Blok nitelikli etiketler (BIM/AAC):** `mahal` (Revit *Space* / AAC *Mahal*)
   bloklarının `MAHAL`/`ROOM`/`ODA`/`NAME` nitelikleri okunur; böylece oda adı
   doğrudan projedeki yazıdan gelir. Alan niteliği (`M²`) de kullanılır.
2. **TEXT/MTEXT etiketleri:** geleneksel CAD planlarında oda adı yazıları.

Etiketleri olmayan kapalı çokgenler **oda sayılmaz**; böylece `area` katmanındaki
boşluklar, `trace_up`/`trace_down` izleyicileri, tavan delikleri, mobilya ve
kolon dikdörtgenleri yerleşime karışmaz. `TAVANDA DELİK`, `… İZİ`, `KANTAR` gibi
etiketler de otomatik eleenir (`NONROOM_LABEL_PATTERNS`).

Etiketler Türkçe/İngilizce anahtar kelimelere göre tipleştirilir (`salon`,
`mutfak`, `yatak`, `banyo`, `wc`, `ofis`, `toplantı`, `koridor`, `giriş`,
`lobi`, `pano`, `depo`, `üretim`, `trafo` …). Listeler `cadgen/rooms.py`
içinde genişletilebilir.

## Sembol kütüphanesi

Program varsayılan olarak kendi basit sembollerini (`CAD_PRIZ`, `CAD_DEDEKTOR` …)
üretir. **Kendi sembol kütüphanenizi** (DWG veya DXF) verirseniz cihazlar oradaki
gerçek bloklarla çizilir:

```bash
CADGen-Windows-CLI.exe -r ref.dwg -a mimari.dwg -o cikti --symbols semboller.dwg
```

- Eşleştirme blok adındaki anahtar kelimelere göre yapılır (`PRIZ-TEK`,
  `DEDEKTOR-DUMAN`, `KAMERA-IP`, `HOPARLOR` …) ve `rules_learned.json`
  içindeki `symbols` tablosundan düzenlenebilir.
- Blok ölçeği, blok boyutu ile cihazın tipik gerçek boyu (priz ≈ 10 cm,
  dedektör ≈ 13 cm, kamera ≈ 20 cm …) karşılaştırılarak kendiliğinden
  ayarlanır; kütüphane m, cm veya mm cinsinden çizilmiş olabilir.
- DWG kütphane için ODA File Converter gerekir (DXF yeterlidir).

## Birimler (mm / metre) ve Revit-AAC çıktıları

Mimari yazılımların (Revit, BricsCAD BIM/AAC) DXF çıktılarında `$INSUNITS`
değeri çoğu zaman `0` (belirtilmemiş) gelir; koordinatlar **mm, cm veya m**
olabilir. Program birimi şu sırayla çözer:

1. `$INSUNITS`
2. **Oda alan etiketi ↔ kapalı çokgen alanı** (BIM çıktılarında en kesin işaret):
   örn. `KORİDOR 427,35 m²` etiketiyle 11495×2070 birimlik çokgen eşleşiyorsa
   birim **santimetre**dir (11495 cm × 2070 cm ≈ 427 m²).
3. Tipik mimari ölçüler (duvar/kaplama kalınlığı 30 birim → duvar 30 cm ise cm;
   kapı genişliği, metin yüksekliği, bina boyutu) üzerinden skor.
- Yerleştirme sabitleri (duvar boşluğu, tavan kenar payı, sembol ölçeği, yazı
  yüksekliği, malzeme tablosu) **metre** tanımlıdır; çizim birimine
  (`_draw_per_m`, mm için 1000) çevrilir. Böylece mm çizimlerde prizler duvarın
  15 cm içinde, semboller görünür boyutta ve tablolar okunur olur.
- Kablo uzunlukları her zaman **metre** olarak raporlanır (çıktı çiziminde mm
  olsa bile).

Katman/oda adları için Türkçe anahtar kelimelere ek olarak İngilizce/AAC adları
da tanınır (`bedroom_en→yatak`, `bath_en→banyo`, `kitchen_en→mutfak`,
`living_en→salon`, `office_en→ofis`, `corridor_en→koridor`, `wc_en→wc`,
`stair_en→merdiven` …). Eşleme `cadgen/rooms.py` içindeki `ROOM_TYPE_KEYWORDS`
ve `_EN_TO_TR` tablosunda genişletilebilir.

## Mimari

```
cadgen/
  geometry.py   çokgen matematiği (alan, içerleme, iç nokta örneklemesi)
  rooms.py      oda/odatipi tespiti
  dwgio.py      DWG↔DXF (ODA File Converter köprüsü)
  rules.py      7 disiplin varsayılan kural şeması + öğrenme birleştirme
  learn.py      referanstan katman + dağılım öğrenme
  symbols.py    programatik sembol blokları
  placement.py  duvar/tavan/köşe yerleşim stratejileri
  routing.py    MST tabanlı dik yol kablolama
  numbering.py  etiket üretimi
  schedule.py   malzeme tablosu çizimi
  disciplines.py tek disiplin çıktısı
  pipeline.py   ana hat
  gui.py        Tkinter arayüz
  __main__.py   CLI
```

## Testler

```bash
pytest -q
```

## Türkiye mevzuatı ve talimatlar

Program, yerleşim kararlarını aşağıdaki Türkiye kaynaklarına dayandırır ve
arayüzün **Talimatlar** sekmesinde bunları disiplin bazında açıklar:

| Disiplin | Dayanak |
|---|---|
| Priz / Güç | Elektrik İç Tesisat Yönetmeliği (ETY), Elektrik Tesisatı Genel Teknik Şartnamesi |
| Aydınlatma | ETY, Genel Teknik Şartnamesi (110/190 cm, 12 W/m², 9 armatür/hat) |
| Yangın | Binaların Yangından Korunması Yönetmeliği (2007) m.75-76; yeni Bina Yangın Yönetmeliği (2028) |
| Anons | Yangın Yönetmeliği + TS EN 54-3 |
| Data | TS EN 50173 (bilişim altyapısı) |
| CCTV | TS EN 62676 |
| Zayıf akım | Genel Teknik Şartnamesi, TS EN 50173 |

**Kural özeti:** Priz 40 cm; anahtar 110 cm; aplik 190 cm; 20 m² üzeri
salon/mutfakta en az 2 priz hattı; priz hattında en fazla 7 priz; yangın butonu
kaçış yollarında, 60 m erişim ve 110-130 cm yükseklik; duman dedektörü
~60-70 m² kapsama.

Her çıktı çizimine, ilgili disiplinin kısa **Uygulama Notları** bloğu da
eklenir (isteye bağlı: kural tablosunda `notes_in_drawing: false`).

> **Uyarı:** Bu program bir yardımcı üretim aracıdır. Nihai proje kararları
> için güncel mevzuat metni ve onay mühendisi kontrolü esastır.

## DWG mi DXF mi? (önemli)

Program **DXF** dosyalarıyla doğrudan, ek program olmadan çalışır. **DWG**
dosyaları için DWG formatı tescilli olduğundan ücretsiz **ODA File Converter**
gereklidir (DWG→DXF çevirir).

- **DXF kullanırsanız:** ODA'ya gerek yok, okuma anında olur. **Önerilen yol.**
- **DWG kullanmak isterseniz:** ODA File Converter kurun
  (<https://www.opendesign.com/guestfiles/oda_file_converter>). Kurulu sürümleri
  otomatik arar; bulunamazsa program sizi bilgilendirir.
- **Ya da:** DWG'yi BricsCAD'te açıp **DXF** kaydedin (File > Save As > DXF) —
  bu en kesin ve en hızlı yoldur.

Çıktı da aynı kurala tabidir: ODA kuruluysa `.dwg`, yoksa `.dxf` üretilir
(program bunu durum penceresinde söyler).

### Performans

Büyük projelerde (100.000+ çizim öğesi, yüzlerce oda) öğrenme ve yerleştirme
**uzamsal indeks** (hücre ızgarası) ile yapılır; öğrenme genellikle birkaç
saniye sürer. Mimari taban her disiplin çıktısına ayrı aktarılır.

Gerçek bir 18,6 MB'lık Revit/AAC kat planında (3.733 varlık, 85 `mahal`
odası, **cm** koordinat, `$INSUNITS=0`) tüm **7 disiplin çıktısı ~30 saniye**
sürmektedir. Aynı planda:

- oda tespiti **67 gerçek oda** verir (etiketsiz çokgenler sayılmaz),
- priz/anahtar/dedektör yerleşimi **kapı açıklıklarının 30 cm ötesine** ve
  **kolonların dışına** konur,
- çıktıdaki cihazların %97-100'ü gerçek oda sınırları içinde kalır.

## Çalışma süresi / takılma sorunu

- Program girdileri okurken **DWG ise** ücretsiz ODA File Converter ile DXF'e
  çevirir; bu adım büyük dosyalarda **1-3 dakika** sürebilir. Ekranın sol
  altındaki durum penceresinde hangi adımda olduğu yazar
  ("DWG -> DXF donusturuluyor...", "DXF okunuyor...").
- Takılma hissi, programın değil; **GUI'yi başka iş parçacığından güncellemekten**
  kaynaklanıyordu ve düzeltildi. Artık durum penceresi her adımda canlı yazar,
  ilerleme çubuğu döner.
- Hâlâ uzun sürerse: girdileri **DXF** olarak kaydedip kullanın (ODA gereksiz,
  okuma anında gerçekleşir).
