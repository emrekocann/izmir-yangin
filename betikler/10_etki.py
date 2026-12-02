"""Etki: İzmir'de en riskli doğal alanın yakınında kaç bina ve kaç kişi var, ilçe ilçe.

Risk yalnız doğal örtülü karelerde tanımlı; evler ise çoğunlukla onların kenarında.
Bu yüzden "etkilenen" = İzmir'in en riskli %10'luk doğal alanına (risk_il_ici >= 90)
ANA_MESAFE metreden yakın kareler. Yangın evlere çoğunlukla sıçrayan kıvılcımla ulaşır;
karşılaştırma için 500 m de hesaplanır.

Kaynaklar:
  - Bina: Microsoft Global ML Building Footprints (uydu görüntüsünden; her binanın merkezi
    kareye düşer). OSM İzmir'de çok eksik: bazı ilçelerde 1000 kişiye 10–15 bina.
  - Nüfus: WorldPop 2025, 100 m (yapı izlerine dağıtılmış tahmin)
  - İlçe sınırı: İzmir sel senaryosu projesinin TKGM tabanlı ilçe sınırları

Çıktı: veri/sonuc/etki_ilce.csv, etki_sonuc.json
"""
import csv
import gzip
import json
import math
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.warp import Resampling, reproject
from scipy.ndimage import distance_transform_edt

from ortak import COZ, CRS, EGE, HAM, KATMAN, KOK, indir

SONUC = KOK / "veri/sonuc"
BINA_DIZIN_URL = "https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv"
BINA_DIZIN = HAM / "bina/dataset-links.csv"
NUFUS_URL = ("https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/TUR/v1/100m/"
             "constrained/tur_pop_2025_CN_100m_R2025A_v1.tif")
NUFUS = HAM / "nufus/tur_pop_2025_CN_100m_R2025A_v1.tif"
ILCE_URL = "https://raw.githubusercontent.com/emrekocann/izmir-sel-senaryosu/main/sinir/izmir_ilce.geojson"
ILCE = HAM / "sinir/izmir_ilce.geojson"
ESIK = 90  # risk_il_ici >= 90: İzmir'in en riskli %10'u
ANA_MESAFE = 200
MESAFELER = (0, 200, 500)  # 0: en riskli karenin kendisi


def tr_baslik(ad: str) -> str:
    """'ALİAĞA' -> 'Aliağa' (Python'un title() Türkçe İ/ı'yı bozar)."""
    kucuk = ad.replace("I", "ı").replace("İ", "i").lower()
    return " ".join(k[:1].replace("i", "İ").replace("ı", "I").upper() + k[1:] for k in kucuk.split())


def izmir_penceresi():
    """İzmir'i kapsayan ızgara penceresi (satır/sütun dilimi)."""
    with rasterio.open(KATMAN / "il_kodu.tif") as s:
        il = s.read(1)
        tf = s.transform
    r, c = np.nonzero(il == EGE.index("İzmir") + 1)
    pay = 10  # 1 km kenar: mesafe hesabı sınırda kesilmesin
    r0, r1 = max(0, r.min() - pay), min(il.shape[0], r.max() + pay + 1)
    c0, c1 = max(0, c.min() - pay), min(il.shape[1], c.max() + pay + 1)
    return (slice(r0, r1), slice(c0, c1)), tf * tf.translation(c0, r0), il


def nufus_izgara(pencere_tf, sekil):
    """WorldPop'u 100 m ızgaraya toplamı koruyarak taşır."""
    indir(NUFUS_URL, NUFUS)
    hedef = np.zeros(sekil, dtype=np.float32)
    with rasterio.open(NUFUS) as s:
        reproject(rasterio.band(s, 1), hedef, dst_transform=pencere_tf, dst_crs=CRS,
                  src_nodata=s.nodata, dst_nodata=0, resampling=Resampling.sum)
    return np.nan_to_num(hedef, nan=0.0)


def quadkey(lon, lat, z=9):
    n = 2 ** z
    x = int((lon + 180) / 360 * n)
    sn = math.sin(math.radians(lat))
    y = int((0.5 - math.log((1 + sn) / (1 - sn)) / (4 * math.pi)) * n)
    return "".join(str(((x >> i) & 1) + 2 * ((y >> i) & 1)) for i in range(z - 1, -1, -1))


def bina_karolari(kutu):
    """Kutuyu kapsayan Türkiye bina karolarının adresleri (zoom 9)."""
    indir(BINA_DIZIN_URL, BINA_DIZIN)
    lo0, la0, lo1, la1 = kutu
    gerekli = {quadkey(lo, la) for lo in np.arange(lo0, lo1 + 0.05, 0.05)
               for la in np.arange(la0, la1 + 0.05, 0.05)}
    with open(BINA_DIZIN, encoding="utf-8") as f:
        return [(r["QuadKey"], r["Url"]) for r in csv.DictReader(f)
                if r["Location"] == "Turkey" and r["QuadKey"] in gerekli]


def bina_izgara(pencere_tf, sekil):
    """Microsoft bina izlerinin merkezlerini karelere sayar."""
    ters = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True)
    x0, y1 = pencere_tf * (0, 0)
    x1, y0 = pencere_tf * (sekil[1], sekil[0])
    lo0, la0 = ters.transform(x0, y0)
    lo1, la1 = ters.transform(x1, y1)
    karolar = bina_karolari((min(lo0, lo1), min(la0, la1), max(lo0, lo1), max(la0, la1)))
    hedefler = [HAM / f"bina/{q}_{i}.csv.gz" for i, (q, _) in enumerate(karolar)]
    print(f"  {len(karolar)} bina karosu indiriliyor...")
    with ThreadPoolExecutor(4) as h:
        list(h.map(lambda t: indir(t[0][1], t[1]), zip(karolar, hedefler)))
    ileri = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
    say = np.zeros(sekil[0] * sekil[1], dtype=np.int64)
    for yol in hedefler:
        lon, lat = [], []
        with gzip.open(yol, "rt") as f:
            for satir in f:
                halka = json.loads(satir)["geometry"]["coordinates"][0]
                xs, ys = zip(*halka[:-1]) if len(halka) > 1 else zip(*halka)
                lon.append(sum(xs) / len(xs))
                lat.append(sum(ys) / len(ys))
        x, y = ileri.transform(lon, lat)
        c, r = ~pencere_tf * (np.asarray(x), np.asarray(y))
        r, c = np.floor(r).astype(int), np.floor(c).astype(int)
        ic = (r >= 0) & (r < sekil[0]) & (c >= 0) & (c < sekil[1])
        say += np.bincount(r[ic] * sekil[1] + c[ic], minlength=say.size)
    return say.reshape(sekil).astype(np.int32)


def main():
    pen, ptf, il_tum = izmir_penceresi()
    izmir = il_tum[pen] == EGE.index("İzmir") + 1
    sekil = izmir.shape
    with rasterio.open(SONUC / "risk_il_ici.tif") as s:
        risk = s.read(1)[pen]
    riskli = izmir & (risk != 255) & (risk >= ESIK)
    # en riskli kareye uzaklık (m); kare merkezleri arası
    uzak = distance_transform_edt(~riskli) * COZ

    indir(ILCE_URL, ILCE)
    ilce = gpd.read_file(ILCE).to_crs(CRS).reset_index(drop=True)
    ad = [tr_baslik(a) for a in ilce["ILCEADI"]]
    ilce_no = rasterize(((g, i + 1) for i, g in enumerate(ilce.geometry)), out_shape=sekil,
                        transform=ptf, fill=0, dtype="int16")
    ilce_no[~izmir] = 0

    nufus = nufus_izgara(ptf, sekil)
    bina = bina_izgara(ptf, sekil)
    print(f"  İzmir: WorldPop nüfus {nufus[izmir].sum():,.0f}, bina {bina[izmir].sum():,}")

    satirlar = []
    for i, a in enumerate(ad, start=1):
        m = ilce_no == i
        if not m.any():
            continue
        s = {"ilce": a, "nufus": round(float(nufus[m].sum())), "bina": int(bina[m].sum()),
             "en_riskli_alan_km2": round(float((m & riskli).sum()) * COZ * COZ / 1e6, 1)}
        for d in MESAFELER:
            k = m & (uzak <= d)
            s[f"bina_{d}m"] = int(bina[k].sum())
            s[f"nufus_{d}m"] = round(float(nufus[k].sum()))
        satirlar.append(s)
    satirlar.sort(key=lambda s: -s[f"nufus_{ANA_MESAFE}m"])

    alanlar = list(satirlar[0])
    with open(SONUC / "etki_ilce.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, alanlar)
        w.writeheader()
        w.writerows(satirlar)

    top = {k: sum(s[k] for s in satirlar) for k in alanlar if k != "ilce"}
    ozet = {"esik": "İzmir doğal alanının en riskli %10'u (risk_il_ici >= 90)",
            "ana_mesafe_m": ANA_MESAFE, "toplam": top, "ilceler": satirlar,
            "kaynak": {"bina": "Microsoft Global ML Building Footprints (2026-02)", "nufus": "WorldPop 2025 R2025A 100 m (constrained)",
                       "ilce": ILCE_URL}}
    (SONUC / "etki_sonuc.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1))

    print(f"\nİzmir, en riskli doğal alan {top['en_riskli_alan_km2']:.0f} km²")
    for d in MESAFELER:
        print(f"  {d:>3} m içinde: {top[f'bina_{d}m']:>8,} bina (%{100 * top[f'bina_{d}m'] / top['bina']:.1f}), "
              f"{top[f'nufus_{d}m']:>9,} kişi (%{100 * top[f'nufus_{d}m'] / top['nufus']:.1f})")
    print(f"\nİlçeler ({ANA_MESAFE} m içinde, kişiye göre):")
    print(f"  {'ilçe':14s} {'kişi':>8s} {'bina':>7s} {'ilçe nüfusu %':>14s} {'riskli km²':>10s} {'bina/1000 kişi':>18s}")
    for s in satirlar:
        print(f"  {s['ilce']:14s} {s[f'nufus_{ANA_MESAFE}m']:>8,} {s[f'bina_{ANA_MESAFE}m']:>7,} "
              f"{100 * s[f'nufus_{ANA_MESAFE}m'] / max(1, s['nufus']):>13.1f}% {s['en_riskli_alan_km2']:>10.1f} "
              f"{1000 * s['bina'] / max(1, s['nufus']):>18.0f}")


if __name__ == "__main__":
    main()
