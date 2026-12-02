"""Ham yangın verisini indirir: EFFIS yanan alan poligonları ve NASA FIRMS yangın noktaları.

Kullanım:  python betikler/01_indir.py            (eksik dosyaları indirir)
           python betikler/01_indir.py --yeniden  (hepsini baştan indirir)

Notlar:
- EFFIS sunucusu büyük bir alan istenince yanıtı yarıda kesebiliyor ya da
  500 kayıtta durduruyor. Bu yüzden Ege 1°x2° karolara bölünerek indirilir;
  her dosyanın geçerli JSON olduğu ve 500 sınırına takılmadığı denetlenir.
- FIRMS ülke dosyaları anahtar istemez; dosyanın Aralık sonuna kadar
  uzandığı denetlenir (kesik inen dosya yeniden indirilir).
"""
import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
EFFIS_DIZIN = KOK / "veri/ham/effis"
FIRMS_DIZIN = KOK / "veri/ham/firms"
YILLAR = range(2017, 2026)

# Ege kutusu: enlem 36–41, boylam 25.5–31.55 (Yunan adaları da girer; il filtresi sonra)
ENLEMLER = [36.0, 37.0, 38.0, 39.0, 40.0]
BOYLAMLAR = [25.5, 27.5, 29.5]

EFFIS_URL = (
    "https://maps.effis.emergency.copernicus.eu/effis?service=WFS&request=GetFeature"
    "&version=1.1.0&typename=ms:modis.ba.poly.{yil}&srsName=EPSG:4326"
    "&bbox={la},{lo},{la2},{lo2},EPSG:4326&outputformat=geojson"
)
FIRMS_URL = "https://firms.modaps.eosdis.nasa.gov/data/country/{urun}/{yil}/{urun}_{yil}_Turkey.csv"
FIRMS_URUNLER = {"modis": "modis", "viirs": "viirs-snpp"}


def indir(url: str, hedef: Path, deneme: int = 3) -> None:
    for i in range(deneme):
        try:
            with urllib.request.urlopen(url, timeout=300) as y:
                hedef.write_bytes(y.read())
            return
        except Exception as e:  # ağ hatası: bekle, tekrar dene
            print(f"  hata ({i + 1}/{deneme}): {e}")
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"indirilemedi: {url}")


def effis_saglam(dosya: Path) -> bool:
    try:
        n = len(json.loads(dosya.read_text())["features"])
    except Exception:
        return False
    if n >= 500:
        raise RuntimeError(f"{dosya.name}: 500 kayıt sınırı; karoyu küçült")
    return True


def firms_saglam(dosya: Path, yil: int) -> bool:
    try:
        with dosya.open() as f:
            son = None
            for son in csv.DictReader(f):
                pass
        return son is not None and son["acq_date"] >= f"{yil}-12-20"
    except Exception:
        return False


def main(yeniden: bool) -> None:
    EFFIS_DIZIN.mkdir(parents=True, exist_ok=True)
    FIRMS_DIZIN.mkdir(parents=True, exist_ok=True)

    for yil in YILLAR:
        for la in ENLEMLER:
            for lo in BOYLAMLAR:
                d = EFFIS_DIZIN / f"ba_{yil}_{la}_{lo}.json"
                if not yeniden and d.exists() and effis_saglam(d):
                    continue
                print(f"EFFIS {yil} {la} {lo}")
                indir(EFFIS_URL.format(yil=yil, la=la, lo=lo, la2=la + 1, lo2=lo + 2.05), d)
                if not effis_saglam(d):
                    raise RuntimeError(f"{d.name} bozuk indi")

    for kisa, urun in FIRMS_URUNLER.items():
        for yil in YILLAR:
            d = FIRMS_DIZIN / f"{kisa}_{yil}.csv"
            if not yeniden and d.exists() and firms_saglam(d, yil):
                continue
            print(f"FIRMS {kisa} {yil}")
            indir(FIRMS_URL.format(urun=urun, yil=yil), d)
            if not firms_saglam(d, yil):
                print(f"  uyarı: {d.name} Aralık sonuna uzanmıyor")

    print("tamam")


if __name__ == "__main__":
    main("--yeniden" in sys.argv)
