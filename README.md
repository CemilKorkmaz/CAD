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

### 1) Hazır exe (önerilen)

1. GitHub sayfası → **Actions** sekmesi → *Windows exe build* → en son **başarılı**
   çalışmaya tıklayın.
2. Sayfanın altındaki **Artifacts** bölümünden
   `CADGen-Windows-GUI` (tek dosya **CADGen.exe**) ve/veya
   `CADGen-Windows-CLI` (tek dosya **CADGen-CLI.exe**) indirin.
3. **CADGen.exe**'yi çift tıklayın. Klasör gerektirmez, tek dosyadır.

Program tek başına çalışır; **BricsCAD ya da başka bir CAD programı gerekmez**.
(Artifact'lar GitHub'ta 90 gün tutulur; daha kalıcı isterseniz kendi
exe'nizi yukarıdaki "Kendi exe'nizi üretmek" adımıyla derleyebilirsiniz.)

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

## Mimari/Mimariden oda algılama

Odalar, kapalı `LWPOLYLINE`/`POLYLINE`/`CIRCLE` çokgenlerinden ve içlerindeki
`TEXT`/`MTEXT` etiketlerinden tespit edilir. Etiketler Türkçe anahtar kelimelere
göre tipleştirilir (`salon`, `mutfak`, `yatak`, `banyo`, `wc`, `ofis`,
`toplantı`, `koridor`, `giriş`, `pano`, `depo` …). Liste `cadgen/rooms.py`
içinde genişletilebilir.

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
