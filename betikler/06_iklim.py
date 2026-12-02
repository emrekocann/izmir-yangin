"""İklim katmanları: uzun dönem (1981–2010) ortalamaları.

Kaynak: CHELSA v2.1 (~1 km, açık). Dünya dosyasının yalnız Ege penceresi
uzaktan okunur, 100 m ızgaraya bilinear örneklenir.

Bu bir "yatkınlık" modeli: hangi yerin iklimi yangına elverişli? O günkü hava
değil, yerin uzun dönem karakteri kullanılır.

Katmanlar:
  yaz_max_sicaklik   en sıcak ayın ortalama en yüksek sıcaklığı (°C)
  yillik_yagis       yıllık toplam yağış (mm)
  yaz_yagis          en sıcak üç ayın toplam yağışı (mm)
  max_kuruluk        havanın en kuru ayındaki buhar basıncı açığı (kPa); yüksek = bitki daha hızlı kurur
  ruzgar             ortalama yüzey rüzgârı (m/s)
"""
import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject, transform_bounds
from rasterio.windows import from_bounds

from ortak import CRS, IZGARA_DOSYA, kaydet_meta, maske, ozet, yaz

TABAN = "/vsicurl/https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/1981-2010/bio/"
DEGISKENLER = {
    # ad: (dosya, açıklama, ek çarpan)
    "yaz_max_sicaklik": ("CHELSA_bio5_1981-2010_V.2.1.tif", "En sıcak ayın en yüksek sıcaklığı (°C)", 1),
    "yillik_yagis": ("CHELSA_bio12_1981-2010_V.2.1.tif", "Yıllık yağış (mm)", 1),
    "yaz_yagis": ("CHELSA_bio18_1981-2010_V.2.1.tif", "En sıcak üç ayın yağışı (mm)", 1),
    "max_kuruluk": ("CHELSA_vpd_max_1981-2010_V.2.1.tif", "En kuru ayın buhar basıncı açığı (kPa)", 0.001),
    "ruzgar": ("CHELSA_sfcWind_mean_1981-2010_V.2.1.tif", "Ortalama yüzey rüzgârı (m/s)", 1),
}
PAY = 0.1  # derece; pencere kenarı payı


def main() -> None:
    with rasterio.open(IZGARA_DOSYA) as s:
        shape, transform = s.shape, s.transform
        lon0, lat0, lon1, lat1 = transform_bounds(CRS, "EPSG:4326", *s.bounds)
    m = maske()

    with rasterio.Env(GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES",
                      GDAL_HTTP_MAX_RETRY=5, GDAL_HTTP_RETRY_DELAY=3, CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
        for ad, (dosya, aciklama, carpan) in DEGISKENLER.items():
            with rasterio.open(TABAN + dosya) as src:
                pencere = from_bounds(lon0 - PAY, lat0 - PAY, lon1 + PAY, lat1 + PAY, src.transform)
                pencere = pencere.round_offsets().round_lengths()
                ham = src.read(1, window=pencere).astype("float32")
                if src.nodata is not None:
                    ham[ham == src.nodata] = np.nan
                ham = (ham * src.scales[0] + src.offsets[0]) * carpan
                src_t = src.window_transform(pencere)
                src_crs = src.crs

            hedef = np.full(shape, np.nan, dtype="float32")
            reproject(ham, hedef, src_transform=src_t, src_crs=src_crs, src_nodata=np.nan,
                      dst_transform=transform, dst_crs=CRS, dst_nodata=np.nan,
                      resampling=Resampling.bilinear)
            # Kıyıda 1 km pikselin denize düşen kısmı boş kalabilir: en yakın komşuyla doldur
            bos = np.isnan(hedef) & m
            if bos.any():
                from scipy.ndimage import distance_transform_edt
                _, (ri, ci) = distance_transform_edt(np.isnan(hedef), return_indices=True)
                hedef = hedef[ri, ci]
                print(f"  {ad}: kıyıda {bos.sum()} hücre en yakın değerle dolduruldu")

            hedef = np.where(m, hedef, np.nan).astype("float32")
            yaz(ad, hedef, nodata=np.nan, aciklama=aciklama)
            kaydet_meta(ad, {"aciklama": aciklama, "kaynak": "CHELSA v2.1 (1981-2010)", "grup": "iklim"})
            ozet(ad, hedef, m)


if __name__ == "__main__":
    main()
