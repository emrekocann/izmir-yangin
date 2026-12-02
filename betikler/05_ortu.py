"""Arazi örtüsü: her 100 m hücrede hangi örtünün yüzde kaç yer kapladığı.

Kaynak: ESA WorldCover 2020 (10 m). Her 100 m hücre 10x10 = 100 küçük pikselden
oluşur; her sınıfın payı doğrudan yüzde olur.

Katmanlar (yüzde, 0–100):
  agac   ağaçlık (orman)       -> asıl yakıt
  cali   çalı / maki           -> Ege'de en kolay tutuşan örtü
  cayir  çayır / otlak         -> hızlı yayılan ince yakıt
  tarim  tarım                 -> anız yakma kaynaklı tutuşma
  yapi   yapılaşmış alan       -> insan varlığı

Uyarı: harita 2020 tarihli. 2017–2019'da yanan ormanlar bu haritada çalı veya
çayır görünebilir. Zamansal test (2024–2025) bundan etkilenmez.
"""
import math

import numpy as np
import rasterio
from rasterio.transform import Affine
from rasterio.warp import Resampling, reproject, transform_bounds

from ortak import CRS, HAM, IZGARA_DOSYA, indir, kaydet_meta, maske, ozet, yaz

URL = ("https://esa-worldcover.s3.eu-central-1.amazonaws.com/v100/2020/map/"
       "ESA_WorldCover_10m_2020_v100_N{lat:02d}E{lon:03d}_Map.tif")
SINIFLAR = {"agac": 10, "cali": 20, "cayir": 30, "tarim": 40, "yapi": 50}
ACIKLAMA = {"agac": "Ağaçlık payı (%)", "cali": "Çalı/maki payı (%)", "cayir": "Çayır/otlak payı (%)",
            "tarim": "Tarım payı (%)", "yapi": "Yapılaşmış alan payı (%)"}
SERIT = 256  # 100 m satır; bellek için şerit şerit işlenir


def main() -> None:
    with rasterio.open(IZGARA_DOSYA) as s:
        (h, w), t = s.shape, s.transform
        lon0, lat0, lon1, lat1 = transform_bounds(CRS, "EPSG:4326", *s.bounds)

    karolar = []
    for lat in range(math.floor(lat0 / 3) * 3, math.ceil(lat1 / 3) * 3, 3):
        for lon in range(math.floor(lon0 / 3) * 3, math.ceil(lon1 / 3) * 3, 3):
            url = URL.format(lat=lat, lon=lon)
            try:
                karolar.append(indir(url, HAM / "worldcover" / url.rsplit("/", 1)[1]))
                print(f"  WorldCover N{lat} E{lon}")
            except FileNotFoundError:
                pass

    sonuc = {ad: np.zeros((h, w), dtype="uint8") for ad in SINIFLAR}
    kaynaklar = [rasterio.open(k) for k in karolar]
    for r0 in range(0, h, SERIT):
        r1 = min(r0 + SERIT, h)
        n = r1 - r0
        t10 = Affine(t.a / 10, 0, t.c, 0, t.e / 10, t.f + t.e * r0)
        ince = np.zeros((n * 10, w * 10), dtype="uint8")
        for src in kaynaklar:
            reproject(rasterio.band(src, 1), ince, dst_transform=t10, dst_crs=CRS,
                      src_nodata=0, dst_nodata=0, init_dest_nodata=False,
                      resampling=Resampling.nearest)
        bloklar = ince.reshape(n, 10, w, 10)
        for ad, kod in SINIFLAR.items():
            sonuc[ad][r0:r1] = (bloklar == kod).sum(axis=(1, 3))
        print(f"  satır {r1}/{h}", end="\r")
    for src in kaynaklar:
        src.close()
    print()

    m = maske()
    for ad, dizi in sonuc.items():
        dizi = np.where(m, dizi, 255).astype("uint8")
        yaz(ad, dizi, nodata=255, aciklama=ACIKLAMA[ad])
        kaydet_meta(ad, {"aciklama": ACIKLAMA[ad], "kaynak": "ESA WorldCover 2020", "grup": "örtü"})
        ozet(ad, dizi.astype("float32"), m)
        print(f"  {'':<22} Ege'nin %{dizi[m].sum() / m.sum():.1f}'i")


if __name__ == "__main__":
    main()
