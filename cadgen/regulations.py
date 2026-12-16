"""Türkiye yönetmelik/şartname referansları ve uygulama talimatları.

Bu modül, programin yerleşim kararlarini Türkiye mevzuatina dayandiran
kılavuz bilgileri tutar. İçerik şu kaynaklara dayanir (son kontrol 2026-12):

- Elektrik İç Tesisat Yönetmeliği (ETY) ve Elektrik Tesisatı Genel Teknik
  Şartnamesi (CSB / EMO proje esasları)  -> priz, anahtar, aydinlatma, pano
- Binaların Yangından Korunması Hakkında Yönetmelik (2007) m.75-76 ve Ek-7
  (yeni Bina Yangın Yönetmeliği 27.11.2026 RG, 01.01.2028'de yürürlük)
  -> yangin algilama/uyari
- TS EN 54 serisi (algilama/uyari), TS EN 50173 (bilişim altyapisi)
- TS EN 62676 (CCTV), SEV/TS standartları (güç/veri)

UYARI: Bu dosya bir "mühendislik kılavuzu"dur; kesin proje kararları için
güncel mevzuat metni ve ilgili standartlar ile projeyi onaylayan mühendis
kontrolü esastir.
"""
from __future__ import annotations

# Kaynaklar (görünen isim -> aciklama/kaynak)
TR_REFERENCES: dict[str, str] = {
    "ETY": "Elektrik İç Tesisat Yönetmeliği (mevzuat.gov.tr)",
    "ETGTS": "Elektrik Tesisatı Genel Teknik Şartnamesi (CSB / EMO esasları)",
    "YGY2007": "Binaların Yangından Korunması Hakkında Yönetmelik (2007), m.75-76, Ek-7",
    "YGY2026": "Bina Yangın Yönetmeliği (27.11.2026 RG, 01.01.2028 yürürlük)",
    "TSEN54": "TS EN 54 serisi — Yangın algılama ve uyarı sistemleri",
    "TSEN50173": "TS EN 50173 — Bilişim teknolojileri altyapılandırma standardı",
    "TSEN62676": "TS EN 62676 — CCTV sistemleri",
}

# Disiplin bazli kisa referans + kilit kurallar
TR_RULES: dict[str, dict] = {
    "priz": {
        "title": "PRİZ / GÜÇ",
        "refs": ["ETY", "ETGTS"],
        "rules": [
            "Prizler zeminden 40 cm yüksekliğe kurulur.",
            "Prizler kapılardan en az 30 cm; pencere ve duvar birleşim "
            "noktalarından en az 50 cm uzakta olur.",
            "20 m²'den büyük salon ve mutfaklara en az 2 priz hattı konur.",
            "1 fazlı priz hattında en fazla 7 priz; priz hattı aydınlatma "
            "hattından ayrı döşenir.",
            "Banyo, WC ve mutfak gibi nemli ortamlarda kapaklı (etanş) priz kullanılır.",
            "Çamaşır makinesi, bulaşık makinesi, fırın, ocak, klima gibi "
            "cihazlar müstakil hattan beslenir.",
            "Konutlarda kullanılan prizler topraklıdır.",
            "Prizler dağıtım kutusu (buat) olarak kullanılamaz.",
        ],
    },
    "data": {
        "title": "DATA / BİLİŞİM",
        "refs": ["TSEN50173"],
        "rules": [
            "Her iş istasyonu için en az 2 veri kanalı planlanır.",
            "Veri kablolama için Cat5e/Cat6 kategori iletken tercih edilir.",
            "Veri panosu / rack, güç panosundan ayrı ve havalandırılabilir alanda bulunur.",
            "Kablolama, güç hatlarından ayrı tava/duvar kanalında geçirilir; "
            "paralel yakın geçişlerde minimum mesafe korunur.",
            "Her kanal uç noktada test edilir; port numaralandırması yapılır.",
        ],
    },
    "yangin": {
        "title": "YANGIN ALGILAMA / UYARI",
        "refs": ["YGY2007", "YGY2026", "TSEN54"],
        "rules": [
            "Yangın uyarı butonları yangın kaçış yollarına kurulur; kattaki "
            "herhangi bir noktadan en yakın butona yatay erişim 60 m'yi geçmez.",
            "Uyarı butonları yerden 110-130 cm yüksekliğe, görünür ve kolay "
            "erişilebilir şekilde konur.",
            "Duman dedektörü kapsaması yaklaşık 60-70 m²/adet (≈10,6 m yarıçap); "
            "ısı dedektörü ≈5,3 m yarıçap esas alınır.",
            "Algılayıcı yerleşimi TS EN 54-14'e göre yapılır.",
            "Buton zorunluluğu: konut dışı 400 m² üzeri 2-4 katlı binalar, "
            "4 kattan çok binalar ve tüm yüksek binalar.",
            "Otomatik algılama zorunluluğu Ek-7 ölçütlerine göre belirlenir.",
            "Yangın hattı yangın dayanımlı kablo (PH30/PH120 veya FE180) ile "
            "beslenir; güç hattından ayrırota edilir.",
        ],
    },
    "anons": {
        "title": "ANONS / SESLİ UYARI (PA)",
        "refs": ["YGY2007", "YGY2026", "TSEN54"],
        "rules": [
            "Sesli uyarı cihazları, binanın kullanıldığı tüm bölümleri "
            "haberdar edecek şekilde yerleştirilir (TS EN 54-3).",
            "Her bölgenin ses seviyesi, arka plan gürültüsünü aşacak düzeyde seçilir.",
            "Hoparlör / siren kablosu yangın dayanımlı türdendir.",
            "Sistem, yangın panelinden bağımsız olarak da çalıştırılabilir "
            "bölge seçimine sahip olur.",
        ],
    },
    "aydinlatma": {
        "title": "AYDINLATMA",
        "refs": ["ETY", "ETGTS"],
        "rules": [
            "Anahtarlar zeminden 110 cm, aplikler 190 cm yüksekliğe konur.",
            "Armatürler tavanın orta noktasına uygun ve eşit aralıklı yerleştirilir.",
            "Konutta en az 2 aydınlatma hattı bulunur.",
            "Bir aydınlatma hattında en fazla 9 armatür bağlanır.",
            "Aydınlatma gücü için yaklaşık 12 W/m² alınabilir.",
            "Aydınlatma hattı ile priz hattı ayrı döşenir.",
            "Yangın aydınlatması ve yönlendirme levhaları ayrı hattı beslenir.",
        ],
    },
    "cctv": {
        "title": "CCTV / GÜVENLİK KAMERASI",
        "refs": ["TSEN62676"],
        "rules": [
            "Kamera yerleşimi TS EN 62676 esaslarına göre yapılır.",
            "Giriş/çıkış, koridor, asansör ve ortak kullanım alanları kamera "
            "kapsamında tutulur; kör nokta bırakılmaz.",
            "Kameralar köşe/kolon köşesine, oda içine bakan açıyla konur.",
            "Kayıt süresi gereksinimi (genelde 30 gün) depolama kapasitesine yansıtılır.",
            "CCTV kayıt cihazı (NVR) güvenli, havalandırılabilir alanda bulunur.",
        ],
    },
    "zayif": {
        "title": "ZAYIF AKIM / TELEFON-TV-İNTERKOM",
        "refs": ["ETGTS", "TSEN50173"],
        "rules": [
            "Zayıf akım noktaları, prizlerle aynı seviyede ve yan yana konur.",
            "TV, telefon ve interkom hatları güç hatlarından ayrı kanalda geçirilir.",
            "Zayıf akım panosu / dağıtım noktası, bakımı kolay erişilebilir olur.",
            "Her daire için ayrı hat ayrılır; uç nokta numaralandırılır.",
        ],
    },
}

# Çıktıya eklenebilecek kisa "Uygulama Notları" (her disiplin)
TR_NOTES: dict[str, list[str]] = {
    d: [f"Kaynak: {', '.join(v['refs'])}"] + v["rules"][:4]
    for d, v in TR_RULES.items()
}


def talimatlar(discipline: str) -> str:
    """Disiplin icin uzun kılavuz metni (GUI Talimatlar sekmesi)."""
    v = TR_RULES.get(discipline)
    if not v:
        return f"{discipline}: kayitli kural yok."
    satirlar = [v["title"], "=" * 50, ""]
    satirlar.append("DAYANAK (Türkiye mevzuatı):")
    for r in v["refs"]:
        satirlar.append(f"  • {r}: {TR_REFERENCES[r]}")
    satirlar.append("")
    satirlar.append("KILIT KURALLAR:")
    for i, k in enumerate(v["rules"], 1):
        satirlar.append(f"  {i}. {k}")
    satirlar.append("")
    satirlar.append(
        "Bu listedeki kurallar, programin yerleşim kararlarini sınırlandırmak "
        "için kullanılır. Nihai proje kararı onay mühendisine aittir.")
    return "\n".join(satirlar)


def tum_talimatlar() -> str:
    """7 disiplinin tamamı icin birlestirilmis kılavuz."""
    parca = [talimatlar(d) for d in
             ("priz", "data", "yangin", "anons", "aydinlatma", "cctv", "zayif")]
    return ("CADGen — Türkiye Mevzuatı Kılavuzu\n"
            "===================================\n\n" + "\n\n".join(parca))


def notes_for(discipline: str) -> list[str]:
    return list(TR_NOTES.get(discipline, []))
