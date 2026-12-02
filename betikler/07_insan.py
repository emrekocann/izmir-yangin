"""İnsan erişimi katmanları: yangınların çoğu insan kaynaklı olduğu için
"insan bu noktaya ne kadar kolay ulaşıyor?" sorusunu ölçer.

Kaynaklar: OpenStreetMap (Türkiye, Geofabrik) ve WorldCover 2020 (05_ortu.py çıktısı).

Katmanlar (metre cinsinden en yakın uzaklık):
  uzaklik_yol          asfalt / araç yolu
  uzaklik_toprak_yol   orman ve tarla yolu (highway=track); ormanın içine erişim
  uzaklik_enerji       elektrik iletim/dağıtım hattı; bilinen tutuşma kaynağı
  uzaklik_yerlesim     yapılaşmış alan (WorldCover yapı payı ≥ %20)
  uzaklik_tarim        tarım alanı (WorldCover tarım payı ≥ %50); anız yakma

Uyarı: OSM bugünkü durumu gösterir. Yangından sonra açılan yollar da haritada
olabilir; etkisi küçük ama sınırlılık olarak not edilir.
"""
import numpy as np
import osmium
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.warp import transform_bounds
from scipy.ndimage import distance_transform_edt
from shapely import LineString

from ortak import COZ, CRS, HAM, IZGARA_DOSYA, KATMAN, indir, kaydet_meta, maske, ozet, yaz

PBF_URL = "https://download.geofabrik.de/europe/turkey-latest.osm.pbf"
YOL = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
       "service", "living_street", "road", "motorway_link", "trunk_link", "primary_link",
       "secondary_link", "tertiary_link"}
TOPRAK = {"track"}
ENERJI = {"line", "minor_line"}


def osm_cizgileri(pbf, kutu) -> dict:
    lon0, lat0, lon1, lat1 = kutu
    cizgi = {"yol": [], "toprak_yol": [], "enerji": []}
    isleyici = (osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY)
                .with_locations()
                .with_filter(osmium.filter.KeyFilter("highway", "power")))
    for nesne in isleyici:
        if not nesne.is_way():
            continue
        hw, pw = nesne.tags.get("highway"), nesne.tags.get("power")
        tur = "yol" if hw in YOL else "toprak_yol" if hw in TOPRAK else "enerji" if pw in ENERJI else None
        if tur is None:
            continue
        try:
            xy = [(n.lon, n.lat) for n in nesne.nodes]
        except osmium.InvalidLocationError:
            continue
        if len(xy) < 2:
            continue
        a = np.asarray(xy)
        if a[:, 0].max() < lon0 or a[:, 0].min() > lon1 or a[:, 1].max() < lat0 or a[:, 1].min() > lat1:
            continue
        cizgi[tur].append(a)
    return cizgi


def uzaklik(hedefler: np.ndarray) -> np.ndarray:
    """Her hücreden en yakın hedef hücreye uzaklık (m)."""
    return distance_transform_edt(~hedefler, sampling=COZ).astype("float32")


def main() -> None:
    with rasterio.open(IZGARA_DOSYA) as s:
        shape, transform = s.shape, s.transform
        kutu = transform_bounds(CRS, "EPSG:4326", *s.bounds)
    m = maske()

    pbf = indir(PBF_URL, HAM / "osm/turkey-latest.osm.pbf")
    print("  OSM okunuyor...")
    cizgiler = osm_cizgileri(pbf, kutu)
    donustur = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)

    katmanlar = {}
    for tur, liste in cizgiler.items():
        geo = []
        for a in liste:
            x, y = donustur.transform(a[:, 0], a[:, 1])
            geo.append(LineString(np.column_stack([x, y])))
        izli = rasterize(((g, 1) for g in geo), out_shape=shape, transform=transform,
                         fill=0, all_touched=True, dtype="uint8").astype(bool)
        print(f"  {tur}: {len(geo)} çizgi, {izli.sum()} hücre")
        katmanlar[f"uzaklik_{tur}"] = uzaklik(izli)

    with rasterio.open(KATMAN / "yapi.tif") as s:
        yapi = s.read(1)
    with rasterio.open(KATMAN / "tarim.tif") as s:
        tarim = s.read(1)
    # Ege dışı (255) tampon hücreler de gerçek örtü değil; uzaklık hesabında hedef sayılmaz
    katmanlar["uzaklik_yerlesim"] = uzaklik((yapi >= 20) & (yapi != 255))
    katmanlar["uzaklik_tarim"] = uzaklik((tarim >= 50) & (tarim != 255))

    aciklama = {
        "uzaklik_yol": ("En yakın araç yoluna uzaklık (m)", "OpenStreetMap"),
        "uzaklik_toprak_yol": ("En yakın toprak/orman yoluna uzaklık (m)", "OpenStreetMap"),
        "uzaklik_enerji": ("En yakın elektrik hattına uzaklık (m)", "OpenStreetMap"),
        "uzaklik_yerlesim": ("En yakın yerleşime uzaklık (m)", "ESA WorldCover 2020"),
        "uzaklik_tarim": ("En yakın tarım alanına uzaklık (m)", "ESA WorldCover 2020"),
    }
    for ad, dizi in katmanlar.items():
        dizi = np.where(m, dizi, np.nan).astype("float32")
        yaz(ad, dizi, nodata=np.nan, aciklama=aciklama[ad][0])
        kaydet_meta(ad, {"aciklama": aciklama[ad][0], "kaynak": aciklama[ad][1], "grup": "insan"})
        ozet(ad, dizi, m)


if __name__ == "__main__":
    main()
