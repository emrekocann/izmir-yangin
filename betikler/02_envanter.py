"""EFFIS karolarını birleştirip Ege yangın envanterini çıkarır.

Çıktı: veri/islenmis/ege_yangin_envanteri.geojson  (tekil, doğal bitki örtüsü yangınları)
       ekrana yıl x (Ege, İzmir) özet tablosu

Kurallar:
- Aynı yangın komşu karolarda tekrar gelir; EFFIS 'id' ile tekilleştirilir.
- Ege = 8 il (İzmir, Manisa, Aydın, Denizli, Muğla, Uşak, Kütahya, Afyonkarahisar).
- Doğal yangın = yanan alanın en az %50'si orman, maki, geçiş veya diğer doğal örtü.
  (Tarla/anız yakmaları ayıklanır.)
- 'esik_30ha' alanı: EFFIS 2020'den sonra küçük yangınları da haritalıyor;
  yıllar arası adil karşılaştırma ve eğitim etiketi için ≥30 ha kullanılır.
"""
import json
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
EGE = {"İzmir", "Manisa", "Aydın", "Denizli", "Muğla", "Uşak", "Kütahya", "Afyonkarahisar"}
DOGAL = ["BROADLEA", "CONIFER", "MIXED", "SCLEROPH", "TRANSIT", "OTHERNATLC"]


def sayi(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def main() -> None:
    kayitlar = {}
    for f in sorted((KOK / "veri/ham/effis").glob("ba_*.json")):
        for ozellik in json.loads(f.read_text())["features"]:
            kayitlar[ozellik["properties"]["id"]] = ozellik

    secilen = []
    for o in kayitlar.values():
        p = o["properties"]
        if p["PROVINCE"] not in EGE:
            continue
        dogal = sum(sayi(p.get(k)) for k in DOGAL)
        if dogal < 50:
            continue
        alan = sayi(p["AREA_HA"])
        o["properties"] = {
            "effis_id": p["id"],
            "tarih": p["FIREDATE"][:10],
            "yil": int(p["FIREDATE"][:4]),
            "il": p["PROVINCE"],
            "ilce": p["COMMUNE"],
            "alan_ha": alan,
            "dogal_yuzde": round(dogal, 1),
            "esik_30ha": alan >= 30,
        }
        secilen.append(o)

    cikti = KOK / "veri/islenmis/ege_yangin_envanteri.geojson"
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.write_text(json.dumps({"type": "FeatureCollection", "features": secilen}, ensure_ascii=False))

    t = defaultdict(lambda: [0, 0.0, 0, 0.0, 0])
    for o in secilen:
        p = o["properties"]
        r = t[p["yil"]]
        r[0] += 1
        r[1] += p["alan_ha"]
        r[4] += p["esik_30ha"]
        if p["il"] == "İzmir":
            r[2] += 1
            r[3] += p["alan_ha"]

    print(f"{'yıl':>4} | {'Ege adet':>8} {'Ege ha':>8} {'≥30ha':>6} | {'İzmir adet':>10} {'İzmir ha':>9}")
    for y in sorted(t):
        r = t[y]
        print(f"{y:>4} | {r[0]:>8} {r[1]:>8.0f} {r[4]:>6} | {r[2]:>10} {r[3]:>9.0f}")
    print(f"toplam {len(secilen)} yangın -> {cikti.relative_to(KOK)}")


if __name__ == "__main__":
    main()
