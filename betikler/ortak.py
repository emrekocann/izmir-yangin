"""Bütün katmanların paylaştığı 100 m ızgara ve yardımcılar.

Izgara: UTM 35K (EPSG:32635), 100 m, Ege'nin 8 ilini 5 km tamponla kapsar.
Her katman veri/katmanlar/<ad>.tif olarak bu ızgaraya birebir hizalı yazılır.
"""
import json
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

KOK = Path(__file__).resolve().parent.parent
HAM = KOK / "veri/ham"
KATMAN = KOK / "veri/katmanlar"
KATMAN.mkdir(parents=True, exist_ok=True)

CRS = "EPSG:32635"
COZ = 100  # metre
EGE = ["İzmir", "Manisa", "Aydın", "Denizli", "Muğla", "Uşak", "Kütahya", "Afyonkarahisar"]
TAMPON = 5000  # metre; kenardaki komşuluk hesapları (eğim, uzaklık) kesilmesin diye

IZGARA_DOSYA = KATMAN / "il_kodu.tif"  # 03_izgara.py üretir; profil buradan okunur


def profil() -> dict:
    with rasterio.open(IZGARA_DOSYA) as s:
        p = s.profile.copy()
    p.update(count=1, compress="deflate", tiled=True, blockxsize=512, blockysize=512)
    return p


def maske() -> np.ndarray:
    """Ege'nin 8 ili içinde kalan hücreler (True)."""
    with rasterio.open(IZGARA_DOSYA) as s:
        return s.read(1) > 0


def yaz(ad: str, dizi: np.ndarray, nodata=None, aciklama: str = "") -> Path:
    p = profil()
    p.update(dtype=str(dizi.dtype), nodata=nodata)
    hedef = KATMAN / f"{ad}.tif"
    with rasterio.open(hedef, "w", **p) as d:
        d.write(dizi, 1)
        if aciklama:
            d.update_tags(1, aciklama=aciklama)
    return hedef


def izgara_kur(sinirlar) -> tuple:
    """Sınırların kapsadığı alandan (tamponlu) 100 m'ye oturtulmuş transform ve boyut."""
    x0, y0, x1, y1 = sinirlar.total_bounds
    x0 = np.floor((x0 - TAMPON) / COZ) * COZ
    y0 = np.floor((y0 - TAMPON) / COZ) * COZ
    x1 = np.ceil((x1 + TAMPON) / COZ) * COZ
    y1 = np.ceil((y1 + TAMPON) / COZ) * COZ
    genislik = int((x1 - x0) / COZ)
    yukseklik = int((y1 - y0) / COZ)
    return from_origin(x0, y1, COZ, COZ), genislik, yukseklik


def indir(url: str, hedef: Path, deneme: int = 3) -> Path:
    """Dosya yoksa indirir; yarım kalan indirmeyi .part ile ayırır."""
    if hedef.exists():
        return hedef
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_suffix(hedef.suffix + ".part")
    for i in range(deneme):
        try:
            with urllib.request.urlopen(url, timeout=600) as y, gecici.open("wb") as f:
                while blok := y.read(1 << 20):
                    f.write(blok)
            gecici.rename(hedef)
            return hedef
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):  # karo yok (ör. denizin üstü)
                raise FileNotFoundError(url) from e
            print(f"  hata ({i + 1}/{deneme}): {e}")
        except Exception as e:
            print(f"  hata ({i + 1}/{deneme}): {e}")
    raise RuntimeError(f"indirilemedi: {url}")


def ozet(ad: str, dizi: np.ndarray, m: np.ndarray) -> None:
    v = dizi[m]
    v = v[np.isfinite(v)] if v.dtype.kind == "f" else v
    print(f"  {ad:<22} min {v.min():>9.2f}  medyan {np.median(v):>9.2f}  max {v.max():>9.2f}")


def kaydet_meta(ad: str, bilgi: dict) -> None:
    dosya = KATMAN / "katmanlar.json"
    meta = json.loads(dosya.read_text()) if dosya.exists() else {}
    meta[ad] = bilgi
    dosya.write_text(json.dumps(meta, ensure_ascii=False, indent=2))


def tr_baslik(ad: str) -> str:
    """'ALİAĞA' -> 'Aliağa' (Python'un title() Türkçe İ/ı'yı bozar)."""
    kucuk = ad.replace("I", "ı").replace("İ", "i").lower()
    return " ".join(k[:1].replace("i", "İ").replace("ı", "I").upper() + k[1:] for k in kucuk.split())
