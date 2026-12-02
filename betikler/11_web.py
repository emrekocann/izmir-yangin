"""Web sitesi verisi: docs/veri/ altına İzmir için görüntü ve GeoJSON.

  risk_guncel.png, risk_sinama_2024.png, risk_sinama_2025.png
      İzmir il içi risk sırası, renkli, Web Mercator (karo hizasına doğrudan oturur)
  risk_veri.png
      tıklama sorgusu için kodlu görüntü: R = İzmir içi sıra (0–99), G = baskın neden
      grubu (0–4), B = Ege içi sıra (0–99); A = 0 ise model alanı dışı
  ilceler.geojson   ilçe sınırı + etki sayıları
  il_sinir.geojson  il dış sınırı
  yanginlar.geojson İzmir'e değen doğal örtü yangınları 2017–2025
  site.json         görüntü sınırları, sınıflar, model ve etki sayıları
"""
import csv
import json

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds

from ortak import CRS, EGE, HAM, KATMAN, KOK, tr_baslik

SONUC = KOK / "veri/sonuc"
WEB = KOK / "docs/veri"
WEB.mkdir(parents=True, exist_ok=True)
IZMIR = EGE.index("İzmir") + 1
MERCATOR = "EPSG:3857"

# İl içi sıraya göre sınıflar (alt sınır dahil). Renkler lejantla aynı (site.json).
SINIFLAR = [
    {"alt": 99, "renk": "#7f1d1d", "tr": "En riskli %1", "en": "Top 1%"},
    {"alt": 95, "renk": "#dc2626", "tr": "%1–5", "en": "1–5%"},
    {"alt": 90, "renk": "#f97316", "tr": "%5–10", "en": "5–10%"},
    {"alt": 70, "renk": "#fcd34d", "tr": "%10–30", "en": "10–30%"},
    {"alt": 0, "renk": "#cfdcc4", "tr": "Diğer orman, maki, çayır", "en": "Other forest, shrub, grassland"},
]
GRUPLAR = [
    {"tr": "Arazi", "en": "Terrain"},
    {"tr": "Bitki örtüsü türü", "en": "Land cover"},
    {"tr": "İklim", "en": "Climate"},
    {"tr": "İnsan erişimi", "en": "Human access"},
    {"tr": "Yeşillik (yakıt)", "en": "Greenness (fuel)"},
]


def onaltilik(renk):
    return tuple(int(renk[i:i + 2], 16) for i in (1, 3, 5))


def izmir_penceresi():
    with rasterio.open(KATMAN / "il_kodu.tif") as s:
        il = s.read(1)
        tf = s.transform
    r, c = np.nonzero(il == IZMIR)
    pen = (slice(r.min(), r.max() + 1), slice(c.min(), c.max() + 1))
    return pen, tf * tf.translation(c.min(), r.min()), il[pen] == IZMIR


def mercatora(dizi, ptf, hedef_tf, hedef_sekil):
    out = np.full(hedef_sekil, 255, dtype=np.uint8)
    reproject(dizi, out, src_transform=ptf, src_crs=CRS, dst_transform=hedef_tf, dst_crs=MERCATOR,
              src_nodata=255, dst_nodata=255, resampling=Resampling.nearest)
    return out


def png_yaz(hedef, bantlar):
    with rasterio.open(hedef, "w", driver="PNG", width=bantlar.shape[2], height=bantlar.shape[1],
                       count=bantlar.shape[0], dtype="uint8") as d:
        d.write(bantlar)


def renkli(sira):
    rgba = np.zeros((4,) + sira.shape, dtype=np.uint8)
    for s in reversed(SINIFLAR):
        m = (sira != 255) & (sira >= s["alt"])
        for k, v in enumerate(onaltilik(s["renk"])):
            rgba[k][m] = v
        rgba[3][m] = 255
    return rgba


def main():
    pen, ptf, izmir = izmir_penceresi()
    sekil = izmir.shape
    x0, y1 = ptf * (0, 0)
    x1, y0 = ptf * (sekil[1], sekil[0])
    mtf, gen, yuk = calculate_default_transform(CRS, MERCATOR, sekil[1], sekil[0], x0, y0, x1, y1)
    msekil = (yuk, gen)
    mx0, my1 = mtf * (0, 0)
    mx1, my0 = mtf * (gen, yuk)
    bati, guney, dogu, kuzey = transform_bounds(MERCATOR, "EPSG:4326", mx0, my0, mx1, my1)
    sinir = [[guney, bati], [kuzey, dogu]]

    def oku(ad):
        with rasterio.open(SONUC / f"{ad}.tif") as s:
            d = s.read(1)[pen].copy()
        d[~izmir] = 255
        return mercatora(d, ptf, mtf, msekil)

    guncel = oku("risk_il_ici")
    png_yaz(WEB / "risk_guncel.png", renkli(guncel))
    for y in (2024, 2025):
        png_yaz(WEB / f"risk_sinama_{y}.png", renkli(oku(f"risk_sinama_{y}")))
    neden, ege = oku("risk_neden"), oku("risk_yuzdelik")
    gecerli = guncel != 255
    veri = np.stack([guncel, np.where(gecerli, neden, 0), np.where(gecerli, ege, 0),
                     np.where(gecerli, 255, 0)]).astype(np.uint8)
    png_yaz(WEB / "risk_veri.png", veri)
    print(f"Görüntüler: {gen}x{yuk} piksel, sınır {sinir}")

    # İlçeler + etki
    ilce = gpd.read_file(HAM / "sinir/izmir_ilce.geojson").to_crs(CRS)
    ilce["ad"] = [tr_baslik(a) for a in ilce["ILCEADI"]]
    with open(SONUC / "etki_ilce.csv", encoding="utf-8") as f:
        etki = {r["ilce"]: r for r in csv.DictReader(f)}
    alanlar = ["nufus", "bina", "en_riskli_alan_km2", "bina_0m", "nufus_0m", "bina_200m", "nufus_200m",
               "bina_500m", "nufus_500m"]
    for a in alanlar:
        ilce[a] = [float(etki[n][a]) if n in etki else 0.0 for n in ilce["ad"]]
    ilce = ilce[["ad"] + alanlar + ["geometry"]]
    ilce["geometry"] = ilce.geometry.simplify(40)
    ilce.to_crs("EPSG:4326").to_file(WEB / "ilceler.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)
    il = gpd.GeoDataFrame(geometry=[ilce.union_all().simplify(40)], crs=CRS)
    il.to_crs("EPSG:4326").to_file(WEB / "il_sinir.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)

    # Yangınlar (İzmir'e değen, doğal örtü)
    env = gpd.read_file(KOK / "veri/islenmis/ege_yangin_envanteri.geojson").to_crs(CRS)
    env = env[env.intersects(il.geometry.iloc[0])].copy()
    env["geometry"] = env.geometry.simplify(30)
    env = env[["yil", "tarih", "alan_ha", "esik_30ha", "geometry"]].sort_values("tarih")
    env.to_crs("EPSG:4326").to_file(WEB / "yanginlar.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)
    print(f"İzmir'e değen yangın: {len(env)}")

    # Site sayıları
    m = json.loads((SONUC / "model_sonuc.json").read_text())
    e = json.loads((SONUC / "etki_sonuc.json").read_text())
    son = m["son_model"]
    site = {
        "sinir": sinir,
        "siniflar": SINIFLAR,
        "gruplar": GRUPLAR,
        "model": {
            "egitim_yangin": m["egitim_yangin"], "son_egitim_yangin": son["egitim_yangin"],
            "model_alani_km2": round(m["model_alani_kare"] / 100),
            "blok_km": m["blok_km"], "variogram_menzil_km": m["variogram_menzil_km"],
            "capraz": m["capraz"],
            "zamansal": {y: {k: v for k, v in m["zamansal"][y]["30ha"].items()} for y in m["zamansal"]},
            "onem": son["onem"],
            "en_riskli_10_neden": son["en_riskli_10_neden"],
            "izmir_dogal_alan_km2": son["izmir_dogal_alan_km2"],
        },
        "etki": {"ana_mesafe_m": e["ana_mesafe_m"], "toplam": e["toplam"]},
    }
    (WEB / "site.json").write_text(json.dumps(site, ensure_ascii=False, indent=1))
    for p in sorted(WEB.iterdir()):
        print(f"  {p.name:24s} {p.stat().st_size / 1024:8.0f} KB")


if __name__ == "__main__":
    main()
