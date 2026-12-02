"""Yangın yatkınlık modeli: eğitim, dürüst doğrulama, risk haritası.

Model alanı: Ege'nin 8 ilinde doğal örtülü kareler (ağaç + çalı + çayır >= %50).
Etiket yalnız doğal örtü yangınlarından geldiği için tarım ve yerleşim kareleri
dışarıda kalır; yoksa model yalnız "ağaç varsa yanar" öğrenirdi.

Her örnek bir (kare, yıl) çiftidir:
  - olumlu: o yıl 30 ha ve üstü bir yangında yanan kare (yangın başına en çok 300 kare;
    ayrıca her yangının toplam ağırlığı eşit, tek bir dev yangın eğitime baskın çıkmasın),
  - olumsuz: o yıl yanmayan rastgele doğal örtülü kareler.
Sabit özellikler (arazi, örtü, iklim, insan) + bir önceki yazın yeşilliği (NDVI).

Model: lojistik regresyon ile sade bir LightGBM'in ortalaması (log-olasılık).
Seçim yalnız mekânsal blok doğrulamayla yapıldı (10/25/50 km ortalaması): yalnız
128 yangın olduğu için karmaşık LightGBM yeni bölgelerde ezberliyor, LR ise sağlam
kalıyor; ikisinin ortalaması her blok boyunda en iyi ya da en iyiye eşit.
Her iki model de log-olasılık ürettiği için "neden riskli" katkıları toplanabilir
(LightGBM: SHAP, LR: katsayı x ortalamadan sapma).

Doğrulama:
  1. Mekânsal blok doğrulama, eğitim yılları 2019–2023. Blok boyu, temel çizgi
     artıklarının variogram menzilinin en az iki katı (alt sınır 10 km); 25 ve 50 km
     ile duyarlılık ve rastgele bölmeyle karşılaştırma da raporlanır.
  2. Zamansal test: 2019–2023 ile eğit, bütün alan üzerinde 2024 ve 2025 yangınlarını sına.
Son model 2019–2025 yangınlarıyla eğitilir ve 2025 yazı yeşilliğiyle güncel harita üretir.

Çıktılar: veri/sonuc/risk_yuzdelik.tif (Ege içi sıra), risk_il_ici.tif (il içi sıra),
risk_neden.tif, risk_sinama_2024/2025.tif (sınama haritaları), model_sonuc.json
"""
import json
import time

import geopandas as gpd
import lightgbm as lgb
import numpy as np
import rasterio
from rasterio.features import rasterize
from scipy.spatial.distance import pdist
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ortak import EGE, KATMAN, KOK, profil

SONUC = KOK / "veri/sonuc"
SONUC.mkdir(parents=True, exist_ok=True)
ENVANTER = KOK / "veri/islenmis/ege_yangin_envanteri.geojson"

GRUPLAR = {
    "Arazi": ["yukseklik", "egim", "guneylik", "tpi_1km"],
    "Örtü": ["agac", "cali", "cayir", "tarim", "yapi"],
    "İklim": ["yaz_max_sicaklik", "yillik_yagis", "yaz_yagis", "max_kuruluk", "ruzgar"],
    "İnsan": ["uzaklik_yol", "uzaklik_toprak_yol", "uzaklik_enerji", "uzaklik_yerlesim", "uzaklik_tarim"],
    "Yeşillik": ["ndvi"],
}
SABIT = [o for g, l in GRUPLAR.items() if g != "Yeşillik" for o in l]
OZELLIK = SABIT + ["ndvi"]
UZAKLIK = [i for i, o in enumerate(OZELLIK) if o.startswith("uzaklik")]
GRUP_NO = np.array([list(GRUPLAR).index(next(g for g, l in GRUPLAR.items() if o in l)) for o in OZELLIK])

EGITIM_YILLARI = range(2019, 2024)
TEST_YILLARI = (2024, 2025)
SON_YILLAR = range(2019, 2026)
YANGIN_BASINA = 300
OLUMSUZ_YIL_BASINA = 20000
KAT = 5
UST_PAY = 0.10  # "en riskli %10"
DUYARLILIK_KM = (25, 50)
TOHUM = 42
PARCA = 500_000

# Sade ağaçlar: yalnız 128 yangın var, derin ağaçlar yangın yerlerini ezberliyor.
LGB_AYAR = dict(n_estimators=200, learning_rate=0.05, num_leaves=4, min_child_samples=1000,
                subsample=0.8, subsample_freq=1, colsample_bytree=0.6, reg_lambda=10.0,
                random_state=TOHUM, verbose=-1)


def oku(ad: str) -> np.ndarray:
    with rasterio.open(KATMAN / f"{ad}.tif") as s:
        return s.read(1)


# ---------------------------------------------------------------- veri

def alan_kur():
    """Model alanı: doğal örtülü ve bütün sabit özellikleri dolu kareler."""
    il = oku("il_kodu")
    ortu = {a: oku(a) for a in ("agac", "cali", "cayir")}
    gecerli = (il > 0) & np.logical_and.reduce([o != 255 for o in ortu.values()])
    dogal = sum(o.astype(np.int16) for o in ortu.values())
    idx = np.flatnonzero(gecerli & (dogal >= 50))
    X = np.empty((idx.size, len(SABIT)), dtype=np.float32)
    for j, ad in enumerate(SABIT):
        X[:, j] = oku(ad).ravel()[idx]
    tamam = np.isfinite(X).all(1)
    return idx[tamam], X[tamam], il.ravel()[idx[tamam]], il.shape


def ndvi(yil: int, idx: np.ndarray) -> np.ndarray:
    return oku(f"ndvi_{yil}").ravel()[idx].astype(np.float32)


def yangin_izgarasi(env, sekil, tf) -> np.ndarray:
    """Her kareye o karede yanan yangının sıra numarası (+1); yoksa 0."""
    if len(env) == 0:
        return np.zeros(sekil, dtype=np.int32)
    return rasterize(((g, i + 1) for i, g in zip(env["sira"], env.geometry)),
                     out_shape=sekil, transform=tf, fill=0, dtype="int32")


def blok_no(idx, genislik, blok_m):
    b = int(blok_m // 100)
    return (idx // genislik // b) * 100000 + (idx % genislik) // b


def ornekler(yillar, idx, X, env, sekil, tf, rng):
    """(kare, yıl) örnekleri: özellik, etiket, kare no, yangın sıra no (olumsuzlar -1)."""
    parcalar = []
    for y in yillar:
        yz = yangin_izgarasi(env[env.yil == y], sekil, tf).ravel()[idx]
        n = ndvi(y - 1, idx)
        pos = []
        for f in np.unique(yz[yz > 0]):
            k = np.flatnonzero(yz == f)
            if k.size > YANGIN_BASINA:
                k = rng.choice(k, YANGIN_BASINA, replace=False)
            pos.append(k)
        pos = np.concatenate(pos) if pos else np.empty(0, int)
        neg = rng.choice(np.flatnonzero(yz == 0), OLUMSUZ_YIL_BASINA, replace=False)
        k = np.concatenate([pos, neg])
        parcalar.append((np.column_stack([X[k], n[k]]),
                         np.r_[np.ones(pos.size), np.zeros(neg.size)].astype(np.int8),
                         k, np.r_[yz[pos] - 1, -np.ones(neg.size, int)]))
    return [np.concatenate(p) for p in zip(*parcalar)]


def agirlik(y, yangin):
    """Her yangının toplam ağırlığı eşit; olumlu ve olumsuz toplamı dengeli."""
    _, ters, sayi = np.unique(yangin, return_inverse=True, return_counts=True)
    w = np.where(y == 1, 1.0 / sayi[ters], 1.0)
    w[y == 1] *= (y == 0).sum() / w[y == 1].sum()
    return w


# ---------------------------------------------------------------- model

def lr_hazirla(X):
    """LR için: uzaklıklar log, eksik NDVI sabit ortanca ile (0.45)."""
    Z = X.astype(np.float64).copy()
    Z[:, UZAKLIK] = np.log1p(Z[:, UZAKLIK])
    Z[:, -1] = np.where(np.isnan(Z[:, -1]), 0.45, Z[:, -1])
    return Z


class Birlesik:
    """LR ve LightGBM log-olasılıklarının ortalaması."""

    def __init__(self, parca="ikisi"):
        self.parca = parca

    def fit(self, X, y, w):
        if self.parca in ("ikisi", "lr"):
            self.lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
            self.lr.fit(lr_hazirla(X), y, logisticregression__sample_weight=w)
        if self.parca in ("ikisi", "lgb"):
            self.lgb = lgb.LGBMClassifier(**LGB_AYAR).fit(X, y, sample_weight=w)
        return self

    def skor(self, X):
        out = []
        if self.parca in ("ikisi", "lr"):
            out.append(self.lr.decision_function(lr_hazirla(X)))
        if self.parca in ("ikisi", "lgb"):
            out.append(self.lgb.predict(X, raw_score=True))
        return np.mean(out, 0)

    def katki(self, X):
        """Özellik başına log-olasılık katkısı (iki modelin ortalaması)."""
        olc, lr = self.lr[0], self.lr[1]
        c_lr = (lr_hazirla(X) - olc.mean_) / olc.scale_ * lr.coef_[0]
        c_lgb = self.lgb.booster_.predict(X, pred_contrib=True)[:, :-1]
        return (c_lr + c_lgb) / 2


def yakalama(skor_olumlu, skor_alan, pay=UST_PAY):
    """En riskli %pay alan, olumluların yüzde kaçını içeriyor."""
    return float((skor_olumlu >= np.quantile(skor_alan, 1 - pay)).mean())


def sira(p):
    """Skor -> yüzdelik sıra (0 en düşük, 99 en riskli %1)."""
    out = np.empty(p.size, dtype=np.uint8)
    out[np.argsort(p, kind="stable")] = (np.arange(p.size) * 100 // max(1, p.size)).astype(np.uint8)
    return out


def il_ici_yaz(hedef, p, idx, il, sekil, aciklama):
    """Skoru her ilin kendi doğal alanı içinde sıraya çevirip GeoTIFF yazar; sırayı döndürür."""
    deger = np.empty(idx.size, dtype=np.uint8)
    for i in range(1, len(EGE) + 1):
        deger[il == i] = sira(p[il == i])
    pr = profil()
    pr.update(dtype="uint8", nodata=255)
    izgara = np.full(sekil[0] * sekil[1], 255, dtype=np.uint8)
    izgara[idx] = deger
    with rasterio.open(hedef, "w", **pr) as d:
        d.write(izgara.reshape(sekil), 1)
        d.update_tags(1, aciklama=aciklama + " (0 en düşük, 99 en riskli %1)")
    return deger


def alan_skor(model, idx, X, yil_ndvi):
    n = ndvi(yil_ndvi, idx)
    return np.concatenate([model.skor(np.column_stack([X[i:i + PARCA], n[i:i + PARCA]]))
                           for i in range(0, idx.size, PARCA)])


# ---------------------------------------------------------------- doğrulama

def variogram(Xs, y, yangin, kare, genislik, rng):
    """Temel çizgi (LR) artıklarının variogramı; yanan/yanmayan dengeli 6000 örnek."""
    m = Birlesik("lr").fit(Xs, y, agirlik(y, yangin))
    art = y - 1 / (1 + np.exp(-m.skor(Xs)))
    s = np.r_[rng.choice(np.flatnonzero(y == 1), 3000, replace=False),
              rng.choice(np.flatnonzero(y == 0), 3000, replace=False)]
    d = pdist(np.column_stack([kare[s] % genislik, kare[s] // genislik]) * 100.0)
    g = 0.5 * pdist(art[s, None], "sqeuclidean")
    kenar = np.array([0, 1, 2, 3, 5, 7.5, 10, 15, 20, 30, 50, 80, 150]) * 1000
    gamma = np.array([g[(d >= a) & (d < b)].mean() for a, b in zip(kenar[:-1], kenar[1:])])
    tavan = gamma[kenar[:-1] >= 30_000].mean()
    menzil = float(kenar[1:][np.argmax(gamma >= 0.95 * tavan)])  # tavana ulaşılan aralığın üst sınırı
    boy = max(10_000, int(np.ceil(2 * menzil / 5000) * 5000))
    return boy, menzil, [(float(a / 1000), float(b / 1000), round(float(v), 4))
                         for a, b, v in zip(kenar[:-1], kenar[1:], gamma)]


def capraz(Xs, y, w, gruplar, bolucu):
    """Kat dışı skorlar -> AUC ve 'en riskli %10' yakalama (kat içi yanmayanlara göre)."""
    sonuc = {}
    for parca in ("lr", "lgb", "ikisi"):
        skor = np.zeros(y.size)
        yak = []
        for tr, te in bolucu.split(Xs, y, gruplar):
            p = Birlesik(parca).fit(Xs[tr], y[tr], w[tr]).skor(Xs[te])
            skor[te] = p
            yak.append(yakalama(p[y[te] == 1], p[y[te] == 0]))
        sonuc[parca] = {"auc": float(roc_auc_score(y, skor)), "ust10": float(np.mean(yak))}
    return sonuc


def grup_kur(yangin, kare, env, tf, genislik, boy):
    """Bir yangının bütün kareleri yangın merkezinin bloğuna düşer (yangın ikiye bölünmesin)."""
    merkez = env.geometry.centroid
    mr = ((tf.f - merkez.y) // 100).astype(int).to_numpy()
    mc = ((merkez.x - tf.c) // 100).astype(int).to_numpy()
    yb = blok_no(mr * genislik + mc, genislik, boy)
    return np.where(yangin >= 0, yb[np.maximum(yangin, 0)], blok_no(kare, genislik, boy))


# ---------------------------------------------------------------- ana akış

AD = {"lr": "LR", "lgb": "LightGBM", "ikisi": "Birleşik"}


def main():
    t0 = time.time()
    rng = np.random.default_rng(TOHUM)
    with rasterio.open(KATMAN / "il_kodu.tif") as s:
        tf = s.transform
    idx, X, il, sekil = alan_kur()
    genislik = sekil[1]
    print(f"Model alanı: {idx.size:,} doğal örtülü kare ({idx.size / 100:,.0f} km²)")

    hepsi = gpd.read_file(ENVANTER).to_crs(profil()["crs"])
    env = hepsi[hepsi.esik_30ha].reset_index(drop=True)
    env["sira"] = np.arange(len(env))

    # --- eğitim örnekleri (2019–2023)
    Xs, ys, kare, yangin = ornekler(EGITIM_YILLARI, idx, X, env, sekil, tf, rng)
    ws = agirlik(ys, yangin)
    n_yangin = len(np.unique(yangin[yangin >= 0]))
    print(f"Eğitim: {int(ys.sum()):,} yanan kare ({n_yangin} yangın), {int((ys == 0).sum()):,} yanmayan kare")

    boy, menzil, vario = variogram(Xs, ys, yangin, kare, genislik, rng)
    print(f"Artıkların mekânsal ilişkisi ≈ {menzil / 1000:.0f} km'de bitiyor -> blok {boy / 1000:.0f} km")

    sonuc = {"model_alani_kare": int(idx.size), "egitim_yanan_kare": int(ys.sum()),
             "egitim_yangin": n_yangin, "egitim_yanmayan_kare": int((ys == 0).sum()),
             "blok_km": boy / 1000, "variogram_menzil_km": menzil / 1000, "variogram": vario,
             "ozellikler": OZELLIK, "lgb_ayar": LGB_AYAR, "capraz": {}, "zamansal": {}}

    bolmeler = [(f"blok_{boy // 1000}km", grup_kur(yangin, kare, env, tf, genislik, boy), GroupKFold(KAT))]
    bolmeler += [(f"blok_{km}km", grup_kur(yangin, kare, env, tf, genislik, km * 1000), GroupKFold(KAT))
                 for km in DUYARLILIK_KM if km * 1000 > boy]
    bolmeler += [("rastgele", None, KFold(KAT, shuffle=True, random_state=TOHUM))]
    for ad, grp, bol in bolmeler:
        r = capraz(Xs, ys, ws, grp, bol)
        sonuc["capraz"][ad] = r
        print(f"  {ad:10s} " + " | ".join(f"{AD[k]} AUC {v['auc']:.3f}, en riskli %10 -> %{100 * v['ust10']:.0f}"
                                          for k, v in r.items()))

    # --- zamansal test: 2019–2023 ile eğit, 2024–2025'i bütün alanda sına
    modeller = {p: Birlesik(p).fit(Xs, ys, ws) for p in ("lr", "lgb", "ikisi")}
    izmir = il == EGE.index("İzmir") + 1
    agac = X[:, SABIT.index("agac")] + rng.random(idx.size) * 1e-3  # eşitlikleri boz
    for y in TEST_YILLARI:
        skor = {p: alan_skor(m, idx, X, y - 1) for p, m in modeller.items()}
        p = skor["ikisi"]
        kayit = {}
        for etiket, e in (("30ha", env[env.yil == y]), ("hepsi", hepsi[hepsi.yil == y])):
            e = e.reset_index(drop=True).assign(sira=lambda d: np.arange(len(d)))
            yz = yangin_izgarasi(e, sekil, tf).ravel()[idx]
            yan = yz > 0
            esik = np.quantile(p, 1 - UST_PAY)
            pay = np.array([(p[yz == i] >= esik).mean() for i in np.unique(yz[yan])])
            k = {"yangin": int(len(e)), "yanan_kare": int(yan.sum()),
                 "auc": float(roc_auc_score(yan, p)), "ust10": yakalama(p[yan], p),
                 "ust20": yakalama(p[yan], p, 0.20),
                 "ust10_lr": yakalama(skor["lr"][yan], skor["lr"]),
                 "ust10_lgb": yakalama(skor["lgb"][yan], skor["lgb"]),
                 "ust10_yalniz_agac": yakalama(agac[yan], agac),
                 "yangin_basina_ust10_medyan": float(np.median(pay)),
                 "yarisi_ust10da_yangin_payi": float((pay > 0.5).mean()),
                 "il_bazinda_ust10": {g: yakalama(p[yan & (il == i + 1)], p)
                                      for i, g in enumerate(EGE) if (yan & (il == i + 1)).any()}}
            if (yan & izmir).any():
                k["izmir_yanan_kare"] = int((yan & izmir).sum())
                k["izmir_ust10"] = yakalama(p[yan & izmir], p[izmir])
                k["izmir_ust20"] = yakalama(p[yan & izmir], p[izmir], 0.20)
            kayit[etiket] = k
            print(f"  {y} ({etiket}, {k['yangin']} yangın, {k['yanan_kare']:,} kare): AUC {k['auc']:.3f}, "
                  f"en riskli %10 -> %{100 * k['ust10']:.0f} (LR %{100 * k['ust10_lr']:.0f}, "
                  f"LightGBM %{100 * k['ust10_lgb']:.0f}, yalnız ağaç payı %{100 * k['ust10_yalniz_agac']:.0f}), "
                  f"en riskli %20 -> %{100 * k['ust20']:.0f}"
                  + (f", İzmir içinde %10 -> %{100 * k['izmir_ust10']:.0f}, %20 -> %{100 * k['izmir_ust20']:.0f}"
                     if "izmir_ust10" in k else ""))
            print(f"      yangın başına medyan %{100 * k['yangin_basina_ust10_medyan']:.0f}; il bazında (Ege eşiği): "
                  + ", ".join(f"{g} %{100 * v:.0f}" for g, v in k["il_bazinda_ust10"].items()))
        sonuc["zamansal"][str(y)] = kayit
        # Sınama haritası: bu yılın yangınlarından ÖNCE bilinenle üretilmiş il içi sıra (web sitesi için)
        il_ici_yaz(SONUC / f"risk_sinama_{y}.tif", p, idx, il, sekil,
                   f"Sınama: 2019–2023 yangınlarıyla eğitilmiş model, {y - 1} yazı yeşilliği; il içi risk sırası")

    # --- son model: 2019–2025, güncel harita 2025 yazı yeşilliğiyle
    if not (KATMAN / "ndvi_2025.tif").exists():
        print("ndvi_2025 yok: güncel harita atlandı (önce 08_ndvi.py 2025)")
    else:
        Xa, ya, _, yangin_a = ornekler(SON_YILLAR, idx, X, env, sekil, tf, rng)
        son = Birlesik().fit(Xa, ya, agirlik(ya, yangin_a))
        p = alan_skor(son, idx, X, 2025)
        yuzdelik = sira(p)
        il_ici = np.empty_like(yuzdelik)
        for i in range(1, len(EGE) + 1):
            il_ici[il == i] = sira(p[il == i])
        pr = profil()
        pr.update(dtype="uint8", nodata=255)
        for ad, deger, acik in (("risk_yuzdelik", yuzdelik, "Ege'nin doğal örtülü alanı içinde"),
                                ("risk_il_ici", il_ici, "kendi ilinin doğal örtülü alanı içinde")):
            izgara = np.full(sekil[0] * sekil[1], 255, dtype=np.uint8)
            izgara[idx] = deger
            with rasterio.open(SONUC / f"{ad}.tif", "w", **pr) as d:
                d.write(izgara.reshape(sekil), 1)
                d.update_tags(1, aciklama=f"Risk sırası, {acik} (0 en düşük, 99 en riskli %1); "
                                          "2019–2025 yangınları, 2025 yazı yeşilliği")

        # Neden riskli: her karede riski en çok artıran özellik grubu
        n = ndvi(2025, idx)
        neden = np.full(sekil[0] * sekil[1], 255, dtype=np.uint8)
        mutlak = np.zeros(len(OZELLIK))
        for i in range(0, idx.size, PARCA):
            c = son.katki(np.column_stack([X[i:i + PARCA], n[i:i + PARCA]]))
            mutlak += np.abs(c).sum(0)
            g = np.stack([c[:, GRUP_NO == k].sum(1) for k in range(len(GRUPLAR))], 1)
            neden[idx[i:i + PARCA]] = g.argmax(1)
        with rasterio.open(SONUC / "risk_neden.tif", "w", **pr) as d:
            d.write(neden.reshape(sekil), 1)
            d.update_tags(1, aciklama="Riski en çok artıran grup: " +
                          ", ".join(f"{i}={g}" for i, g in enumerate(GRUPLAR)))

        onem = mutlak / mutlak.sum()
        lr = son.lr[1]
        ust = yuzdelik >= 90
        nd = neden[idx]
        sonuc["son_model"] = {
            "ndvi_yili": 2025, "egitim_yanan_kare": int(ya.sum()),
            "egitim_yangin": int(len(np.unique(yangin_a[yangin_a >= 0]))),
            "onem": {o: round(float(v), 4) for o, v in sorted(zip(OZELLIK, onem), key=lambda t: -t[1])},
            "lr_yon": {o: round(float(c), 3) for o, c in zip(OZELLIK, lr.coef_[0])},
            "neden_gruplari": list(GRUPLAR),
            "en_riskli_10_neden": {g: round(float((nd[ust] == k).mean()), 3) for k, g in enumerate(GRUPLAR)},
            "izmir_ege_en_riskli_10_km2": round(float((ust & izmir).sum()) / 100, 1),
            "izmir_dogal_alan_km2": round(float(izmir.sum()) / 100, 1),
        }
        print("Önem (ortalama katkı payı; LR yönü: + değer arttıkça risk artar):")
        for o, v in sonuc["son_model"]["onem"].items():
            print(f"  {o:20s} %{100 * v:4.1f}  LR yön {sonuc['son_model']['lr_yon'][o]:+.2f}")
        print("En riskli %10'da baskın neden: " + ", ".join(
            f"{g} %{100 * v:.0f}" for g, v in sonuc["son_model"]["en_riskli_10_neden"].items()))

    (SONUC / "model_sonuc.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1))
    print(f"Bitti ({(time.time() - t0) / 60:.1f} dk)")


if __name__ == "__main__":
    main()
