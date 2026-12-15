CADGen — referans BricsCAD projesinden öğrenip mimari projeye **7 ayrı disiplin çizimi** (priz, data, yangın, anons, aydınlatma, CCTV, zayıf akım) üreten bağımsız Windows programı. BricsCAD gerekmez; çıktı DWG (ODA File Converter kuruluysa) veya DXF.

## İndir

| Dosya | Ne işe yarar |
|---|---|
| **CADGen.exe** | Grafik arayüz — dosya seç, kuralları düzenle, **Çalıştır**'a bas. Klasör gerektirmez, tek dosya. |
| CADGen-CLI.exe | Komut satırı sürümü (otomasyon/script için): `CADGen-CLI.exe --reference ref.dwg --architecture mimari.dwg --output cikti/` |

Çoğu kişi **CADGen.exe**'yi kullanmalıdır; arayüzden çift tıkla çalışır.

## Bu sürümde

- Tek dosya exe (klasör dağıtımı yok)
- numpy dahil — "No module named numpy" hatası düzeltildi
- 7 ayrı disiplin çıktısı: yerleşim + bağlantı hatları + numaralandırma + malzeme listesi
- Referanstan katman/sembol/oda-adedi öğrenme + düzenlenebilir `rules_learned.json`

## Not

DWG çıktısı için (opsiyonel) ücretsiz ODA File Converter kurulu olmalı; kurulu değilse çıktı otomatik DXF olur.
