"""100 m Ege ızgarasını kurar: her hücreye il kodu (1–8) yazar, il dışı 0.

Kaynak: TKGM il sınırları (veri/ham/sinir/tkgm_il.json).
"""
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize

from ortak import CRS, EGE, HAM, IZGARA_DOSYA, izgara_kur, kaydet_meta


def main() -> None:
    iller = gpd.read_file(HAM / "sinir/tkgm_il.json").rename(columns={"text": "il"})
    ege = iller[iller.il.isin(EGE)].to_crs(CRS)
    eksik = set(EGE) - set(ege.il)
    if eksik:
        raise SystemExit(f"sınırı bulunamayan il: {eksik}")

    transform, w, h = izgara_kur(ege)
    kod = {il: i + 1 for i, il in enumerate(EGE)}
    dizi = rasterize(
        ((g, kod[il]) for g, il in zip(ege.geometry, ege.il)),
        out_shape=(h, w), transform=transform, fill=0, dtype="uint8",
    )
    profil = dict(driver="GTiff", width=w, height=h, count=1, dtype="uint8", crs=CRS,
                  transform=transform, nodata=0, compress="deflate", tiled=True,
                  blockxsize=512, blockysize=512)
    with rasterio.open(IZGARA_DOSYA, "w", **profil) as d:
        d.write(dizi, 1)
        d.update_tags(**{f"kod_{v}": k for k, v in kod.items()})

    kaydet_meta("il_kodu", {"aciklama": "Ege il kodu (1-8), il dışı 0", "kaynak": "TKGM",
                            "kodlar": kod})
    print(f"ızgara {w} x {h} hücre ({w * h / 1e6:.1f} M), Ege içi {np.count_nonzero(dizi) / 1e6:.2f} M hücre "
          f"= {np.count_nonzero(dizi) / 100:.0f} km²")
    for il, k in kod.items():
        print(f"  {il:<15} {np.count_nonzero(dizi == k) / 100:>8.0f} km²")


if __name__ == "__main__":
    main()
