"""Yaz yeşillik (NDVI) katmanları, yıl yıl: ndvi_2018 ... ndvi_2024.

NDVI = (yakın kızılötesi - kırmızı) / (yakın kızılötesi + kırmızı)
  ~0.15 yerleşim / çıplak toprak, ~0.4 tarım / seyrek maki, ~0.6+ orman.
Yaz NDVI'si hem yakıtın ne kadar yoğun olduğunu hem de yazın ne kadar kuruduğunu gösterir.

Neden yıl yıl? Sızıntıyı önlemek için: Y yılındaki bir yangın için modele
Y-1 yazının NDVI'si verilir, yani yangından ÖNCEKİ bitki örtüsü. Yangın
sonrası görüntü kullanılırsa model "yeşil değilse yanmıştır" diye hile yapar.

Kaynak: Sentinel-2 L2A Collection 1 (ESA'nın bütün arşivi aynı işleme
sürümüyle yeniden üretmiş hali), AWS Earth Search. 2018'den başlar; böylece
bütün yıllar tutarlıdır. Sonuç: NDVI 2018-2024 -> yangın yılları 2019-2025.

Seçim: her yaz (1 Haziran - 15 Eylül), her 100x100 km karoyu geçen her yörüngeden
en dolu ve en az bulutlu 3 görüntü. (Yalnız bulutluluğa bakmak, yörünge kenarındaki
yarı boş görüntüleri öne çıkarıyor.) Bulut/gölge maskelenir, piksel başına medyan alınır.

Okuma: kırmızı, kızılötesi ve bulut maskesi (SCL) 80 m'lik hazır küçük kopyalarından.
Bu arşivde SCL'nin küçük kopyası sınıf korunarak üretilmiş (tam çözünürlüğün 4x4 blok
çoğunluğuyla %90 uyumlu) ve 4 kat hızlı. Kalan uyumsuzluk bulut kenarlarında olduğu için
bulut ve gölgenin 80 m çevresi de maskelenir.
(Not: Planetary Computer'da SCL küçük kopyası sınıf ortalamasıyla üretilmiş, kullanılamaz;
o arşiv bu hacimde okumada 403/DNS hatalarıyla Ege'nin üçte birini boş bıraktı.)

Her karonun sonucu veri/ham/ndvi_karo/ altına kaydedilir; yarıda kalan çalışma
yeniden başlatılınca yalnız eksik karoları işler.

Kullanım: python 08_ndvi.py [yıl ...]    (yıl verilmezse 2018-2024)
"""
import re
import sys
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import rasterio
from pystac_client import Client
from rasterio.warp import Resampling, reproject, transform_bounds
from scipy.ndimage import binary_dilation

from ortak import CRS, EGE, HAM, IZGARA_DOSYA, kaydet_meta, maske, ozet, yaz

STAC = "https://earth-search.aws.element84.com/v1"
KOLEKSIYON = "sentinel-2-c1-l2a"
# Collection 1'de 2022 yazı yok (yeniden işleme tamamlanmamış). O yıl için eski
# arşiv kullanılır; işleme sürümü farkı komşu yıllarla karşılaştırılarak denetlenir.
YEDEK_KOLEKSIYON = "sentinel-2-l2a"
YILLAR = range(2018, 2026)
YORUNGE_BASINA = 3
GECERLI_SCL = (4, 5, 7)  # bitki, çıplak, sınıflanmamış; bulut/gölge/su/kar dışarıda
BULUT_SCL = (3, 8, 9, 10)  # gölge, orta/yüksek olasılıklı bulut, ince sirrus
BANT_OVR = 2   # 10 m bant: 2., 4., 8. küçültme -> indeks 2 = 80 m
SCL_OVR = 1    # 20 m SCL: 2., 4. küçültme -> indeks 1 = 80 m
MIN_YANSIMA = 0.005  # bunun altı güvenilmez (NDVI ±1'e kaçar)
KARO_DIZIN = HAM / "ndvi_karo"
GDAL_ORTAM = dict(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                  GDAL_HTTP_MAX_RETRY=5, GDAL_HTTP_RETRY_DELAY=3)


def sahneler(yil: int, kutu) -> tuple:
    katalog = Client.open(STAC)
    for koleksiyon in (KOLEKSIYON, YEDEK_KOLEKSIYON):
        itemlar = list(katalog.search(collections=[koleksiyon], bbox=kutu,
                                      datetime=f"{yil}-06-01/{yil}-09-15",
                                      query={"eo:cloud_cover": {"lt": 20}}, max_items=10000).items())
        if len(itemlar) > 100:  # tam bir yaz için Ege'de ~900+ sahne beklenir
            break
        print(f"  {koleksiyon}: {yil} için yalnız {len(itemlar)} sahne, yedek arşive geçiliyor")
    else:
        return {}, None
    gruplar = {}
    for it in itemlar:
        p = it.properties
        karo = p["grid:code"].removeprefix("MGRS-")
        yorunge = re.search(r"_R(\d{3})_", p["s2:product_uri"]).group(1)
        gruplar.setdefault(karo, {}).setdefault(yorunge, []).append(it)

    def puan(i):
        p = i.properties
        return (round(p.get("s2:nodata_pixel_percentage", 0) / 10), p["eo:cloud_cover"])

    secim = {karo: [i for liste in yorungeler.values() for i in sorted(liste, key=puan)[:YORUNGE_BASINA]]
             for karo, yorungeler in gruplar.items()}
    return secim, koleksiyon


def yansima(item, ad: str, **acma):
    """Bandı okur, yansımaya çevirir (DN * ölçek + kayma).

    Eski arşivde (sentinel-2-l2a) piksel değerlerinden -0.1 kayma zaten düşülmüş,
    ama görüntü bilgisi hâlâ kaymayı bildiriyor. İki kez düşmemek için orada kayma 0.
    (Kontrol: aynı karo, Temmuz kırmızı bant medyanı eski 2022'de ~990, yeni arşivde ~1900.)
    """
    bant = item.assets[ad].extra_fields["raster:bands"][0]
    kayma = 0.0 if item.collection_id == YEDEK_KOLEKSIYON else bant.get("offset", 0)
    with rasterio.open(item.assets[ad].href, **acma) as s:
        dn = s.read(1)
        t, crs = s.transform, s.crs
    r = dn.astype("float32") * bant.get("scale", 1) + kayma
    r[dn == 0] = np.nan  # 0 = veri yok
    return r, t, crs


def sahne_ndvi(item):
    """Bir sahnenin 80 m NDVI'si (sahnenin kendi UTM ızgarasında)."""
    kirmizi, t, crs = yansima(item, "red", overview_level=BANT_OVR)
    nir, _, _ = yansima(item, "nir", overview_level=BANT_OVR)
    with rasterio.open(item.assets["scl"].href, overview_level=SCL_OVR) as s:
        scl = s.read(1)
    if not (kirmizi.shape == nir.shape == scl.shape):
        raise ValueError(f"boyut uyuşmuyor {kirmizi.shape} {nir.shape} {scl.shape}")

    bulut_cevresi = binary_dilation(np.isin(scl, BULUT_SCL), iterations=1)
    gecerli = (np.isin(scl, GECERLI_SCL) & ~bulut_cevresi
               & (kirmizi >= MIN_YANSIMA) & (nir >= MIN_YANSIMA))
    ndvi = np.full(kirmizi.shape, np.nan, dtype="float32")
    ndvi[gecerli] = (nir[gecerli] - kirmizi[gecerli]) / (nir[gecerli] + kirmizi[gecerli])
    return ndvi, t, crs


def karo_isle(yil: int, karo: str, itemlar) -> tuple:
    """Karonun yaz medyan NDVI'sini üretir ve diske yazar. (dosya, kullanılan sahne, hatalar)"""
    hedef = KARO_DIZIN / f"{yil}_{karo}.tif"
    if hedef.exists():
        return hedef, None, []
    yigin, t0, crs0, hatalar = [], None, None, []
    with rasterio.Env(**GDAL_ORTAM):
        for it in itemlar:
            for deneme in range(3):
                try:
                    ndvi, t, crs = sahne_ndvi(it)
                    break
                except Exception as e:
                    if deneme == 2:
                        hatalar.append(f"{it.id}: {str(e)[:120]}")
                        ndvi = None
                    else:
                        time.sleep(5 * (deneme + 1))
            if ndvi is None:
                continue
            if t0 is None:
                t0, crs0 = t, crs
            if t != t0 or (yigin and ndvi.shape != yigin[0].shape):
                continue  # aynı karonun bütün sahneleri aynı ızgarada olmalı
            yigin.append(ndvi)
    # Sahnelerin yarısından fazlası okunamadıysa karoyu kaydetme; sonraki çalıştırmada yeniden denensin
    if not yigin or len(hatalar) > len(itemlar) / 2:
        return None, len(yigin), hatalar
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # denizde bütün sahneler boş: beklenen
        med = np.nanmedian(np.stack(yigin), axis=0).astype("float32")
    KARO_DIZIN.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_suffix(".part.tif")
    with rasterio.open(gecici, "w", driver="GTiff", width=med.shape[1], height=med.shape[0], count=1,
                       dtype="float32", crs=crs0, transform=t0, nodata=np.nan, compress="deflate") as d:
        d.write(med, 1)
        d.update_tags(sahne=len(yigin))
    gecici.rename(hedef)
    return hedef, len(yigin), hatalar


def yil_isle(yil: int) -> bool:
    with rasterio.open(IZGARA_DOSYA) as s:
        shape, transform = s.shape, s.transform
        kutu = list(transform_bounds(CRS, "EPSG:4326", *s.bounds))
        il = s.read(1)
    m = il > 0

    karolar, koleksiyon = sahneler(yil, kutu)
    print(f"{yil}: {koleksiyon}, {len(karolar)} karo, {sum(map(len, karolar.values()))} sahne", flush=True)
    if len(karolar) < 30:  # Ege'yi kapsayan 33 karo var (2'si yalnız deniz)
        print(f"  HATA: {yil} için yeterli karo bulunamadı")
        return False
    dosyalar, eksik = [], []
    with ThreadPoolExecutor(max_workers=12) as havuz:
        isler = {havuz.submit(karo_isle, yil, k, v): k for k, v in karolar.items()}
        for is_ in as_completed(isler):
            karo = isler[is_]
            dosya, n, hatalar = is_.result()
            for h in hatalar:
                print(f"    {karo} atlandı {h}")
            if dosya is None:
                eksik.append(karo)
            else:
                dosyalar.append(dosya)

    if eksik:
        print(f"  EKSİK KARO: {sorted(eksik)} -> betiği yeniden çalıştırın; tamamlananlar atlanır")
        return False

    toplam = np.zeros(shape, dtype="float32")
    adet = np.zeros(shape, dtype="uint8")
    for dosya in dosyalar:
        hedef = np.full(shape, np.nan, dtype="float32")
        with rasterio.open(dosya) as src:
            reproject(rasterio.band(src, 1), hedef, dst_transform=transform, dst_crs=CRS,
                      dst_nodata=np.nan, resampling=Resampling.average)
        v = np.isfinite(hedef)
        toplam[v] += hedef[v]
        adet[v] += 1

    with np.errstate(all="ignore"):
        ndvi = np.where(adet > 0, toplam / adet, np.nan)
    ndvi = np.where(m, ndvi, np.nan).astype("float32")
    ad = f"ndvi_{yil}"
    aciklama = f"{yil} yazı (Haz-Eyl) medyan NDVI"
    yaz(ad, ndvi, nodata=np.nan, aciklama=aciklama)
    kaydet_meta(ad, {"aciklama": aciklama, "kaynak": f"Sentinel-2 L2A, AWS Earth Search ({koleksiyon})",
                     "grup": "uydu", "yil": yil})
    ozet(ad, ndvi, m & np.isfinite(ndvi))
    bos = np.isnan(ndvi) & m
    print("  boş hücre %: " + ", ".join(f"{il_ad} {bos[il == k + 1].mean() * 100:.2f}"
                                        for k, il_ad in enumerate(EGE)), flush=True)
    return True


def main() -> None:
    yillar = [int(a) for a in sys.argv[1:]] or list(YILLAR)
    basarisiz = [y for y in yillar if not yil_isle(y)]
    if basarisiz:
        raise SystemExit(f"tamamlanamayan yıllar: {basarisiz}")


if __name__ == "__main__":
    main()
