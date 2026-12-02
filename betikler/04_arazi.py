"""Arazi katmanları: yükseklik, eğim, güneye bakma, topoğrafik konum.

Kaynak: Copernicus DEM GLO-90 (açık, AWS). 100 m ızgaraya bilinear örneklenir.

Katmanlar:
  yukseklik   metre
  egim        derece; dik yamaçta ateş yukarı hızla tırmanır
  guneylik    -1 (kuzeye bakar) .. +1 (güneye bakar); güney yamaçlar daha çok
              güneş alır, bitki daha kurudur. Düz alanda 0.
  tpi_1km     hücrenin 1 km çevresine göre yükseltisi (m); + sırt, - vadi
"""
import math

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject, transform_bounds
from scipy.ndimage import uniform_filter

from ortak import COZ, CRS, HAM, IZGARA_DOSYA, indir, kaydet_meta, maske, ozet, yaz

URL = ("https://copernicus-dem-90m.s3.amazonaws.com/Copernicus_DSM_COG_30_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM/"
       "Copernicus_DSM_COG_30_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM.tif")


def main() -> None:
    with rasterio.open(IZGARA_DOSYA) as s:
        shape, transform = s.shape, s.transform
        lon0, lat0, lon1, lat1 = transform_bounds(CRS, "EPSG:4326", *s.bounds)

    dem = np.full(shape, np.nan, dtype="float32")
    for lat in range(math.floor(lat0), math.ceil(lat1)):
        for lon in range(math.floor(lon0), math.ceil(lon1)):
            url = URL.format(ns="N", lat=lat, ew="E", lon=lon)
            try:
                f = indir(url, HAM / "dem" / url.rsplit("/", 1)[1])
            except FileNotFoundError:
                continue  # deniz
            parca = np.full(shape, np.nan, dtype="float32")
            with rasterio.open(f) as src:
                reproject(rasterio.band(src, 1), parca, dst_transform=transform, dst_crs=CRS,
                          dst_nodata=np.nan, resampling=Resampling.bilinear)
            dem = np.where(np.isnan(dem), parca, dem)
            print(f"  DEM N{lat} E{lon}")

    m = maske()
    eksik = np.isnan(dem) & m
    if eksik.any():
        raise SystemExit(f"Ege içinde yüksekliği olmayan {eksik.sum()} hücre var")
    dem_d = np.nan_to_num(dem, nan=0.0)  # deniz = 0 m; eğim hesabı kıyıda bozulmasın

    dz_satir, dz_sutun = np.gradient(dem_d, COZ)
    gx = dz_sutun          # doğuya doğru artış
    gy = -dz_satir         # kuzeye doğru artış (satırlar güneye ilerler)
    gr = np.hypot(gx, gy)
    egim = np.degrees(np.arctan(gr)).astype("float32")
    # Yamaç, yükseltinin azaldığı yöne bakar. Kuzeye doğru yükseliyorsa yamaç güneye bakar.
    guneylik = np.where(gr > 0.02, gy / np.maximum(gr, 1e-9), 0).astype("float32")
    tpi = (dem_d - uniform_filter(dem_d, size=21)).astype("float32")  # 21 hücre ≈ 2 km kare

    katmanlar = {
        "yukseklik": (dem.astype("float32"), "Yükseklik (m)"),
        "egim": (egim, "Eğim (derece)"),
        "guneylik": (guneylik, "Güneye bakma: -1 kuzey, +1 güney, 0 düz"),
        "tpi_1km": (tpi, "Çevresine göre yükselti (m): + sırt, - vadi"),
    }
    for ad, (dizi, aciklama) in katmanlar.items():
        dizi = np.where(m, dizi, np.nan).astype("float32")
        yaz(ad, dizi, nodata=np.nan, aciklama=aciklama)
        kaydet_meta(ad, {"aciklama": aciklama, "kaynak": "Copernicus DEM GLO-90", "grup": "arazi"})
        ozet(ad, dizi, m)


if __name__ == "__main__":
    main()
