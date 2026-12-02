// Önceden hesaplanmış veri (betikler/11_web.py üretir). Sayfadaki bütün sayılar buradan gelir.

/** JSON dosyası. 'no-cache': veri yeniden üretildiğinde eski kopya gösterilmez. */
export async function jsonOku(yol) {
  const yanit = await fetch(yol, { cache: 'no-cache' });
  if (!yanit.ok) throw new Error(`${yol}: ${yanit.status}`);
  return yanit.json();
}

const DOSYALAR = { site: 'veri/site.json', ilceler: 'veri/ilceler.geojson', yanginlar: 'veri/yanginlar.geojson' };

/** { site, ilceler, yanginlar } — hepsi birlikte yüklenir. */
export async function veriYukle() {
  const adlar = Object.keys(DOSYALAR);
  const sonuclar = await Promise.all(adlar.map((ad) => jsonOku(DOSYALAR[ad])));
  return Object.fromEntries(adlar.map((ad, i) => [ad, sonuclar[i]]));
}

export const IL_SINIRI = 'veri/il_sinir.geojson';
export const GUNCEL_RISK = 'veri/risk_guncel.png';
export const RISK_VERISI = 'veri/risk_veri.png';
export const sinamaRiski = (yil) => `veri/risk_sinama_${yil}.png`;
