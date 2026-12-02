// Etki sekmesi: İzmir'in en riskli %10'luk doğal alanına yakın oturan kişi ve
// bina, ilçe ilçe. Mesafe 200 m (ana) ya da 500 m seçilir.
import { T, sayi } from '../cekirdek/dil.js';
import { GUNCEL_RISK } from '../cekirdek/veri.js';
import { kacis, lejantOgesi, listeDinle, riskLejanti, sayiKutulari, secimDinle, secimHtml, yuzde } from '../cekirdek/bicim.js';

const SECILI = { color: '#1d4ed8', weight: 3, fillOpacity: 0.04, fillColor: '#1d4ed8' };
const NORMAL = { color: '#64748b', weight: 0.8, fillOpacity: 0, opacity: 0.8 };

export function etkiSekmesi({ site, ilceler, harita }) {
  const h = harita.harita;
  let icerik = null, mesafe = site.etki.ana_mesafe_m, secili = null;
  const katmanlar = new Map();
  const ilceKatmani = L.geoJSON(ilceler, {
    style: () => NORMAL,
    onEachFeature: (o, k) => {
      katmanlar.set(o.properties.ad, k);
      k.on('click', (olay) => { L.DomEvent.stopPropagation(olay); sec(o.properties.ad); });
    },
  });
  const ozellik = (ad) => ilceler.features.find((f) => f.properties.ad === ad).properties;
  const top = site.etki.toplam;

  function sec(ad) {
    if (secili) katmanlar.get(secili)?.setStyle(NORMAL);
    secili = ad === secili ? null : ad;
    if (secili) {
      const k = katmanlar.get(secili);
      k.setStyle(SECILI).bringToFront();
      harita.sigdir(k.getBounds(), 13);
    } else harita.ilGorunumu();
    ciz();
  }

  function secimKutusu() {
    if (!secili) return '';
    const p = ozellik(secili);
    return `<div class="kutu not"><p><b>${kacis(secili)}</b></p>
      ${sayiKutulari([
        [sayi(p[`nufus_${mesafe}m`]), T(`kişi (ilçe nüfusunun ${yuzde(p[`nufus_${mesafe}m`] / Math.max(1, p.nufus), 1)})`, `people (${yuzde(p[`nufus_${mesafe}m`] / Math.max(1, p.nufus), 1)} of the district)`)],
        [sayi(p[`bina_${mesafe}m`]), T('bina', 'buildings')],
        [`${sayi(p.en_riskli_alan_km2, 1)} km²`, T('ilçedeki en riskli doğal alan', 'riskiest natural area in the district')],
        [sayi(p.nufus_0m), T('kişi doğrudan bu alanın içinde', 'people right inside this area')],
      ])}</div>`;
  }

  function ciz() {
    if (!icerik) return;
    const sirali = ilceler.features.map((f) => f.properties)
      .filter((p) => p[`nufus_${mesafe}m`] >= 1)
      .sort((a, b) => b[`nufus_${mesafe}m`] - a[`nufus_${mesafe}m`]);
    icerik.innerHTML = `
      <h2>${T('Riskli alanın yanında kim yaşıyor?', 'Who lives next to the riskiest land?')}</h2>
      <p>${T(`Yangın evlere çoğunlukla rüzgârın taşıdığı kıvılcımla ulaşır. Burada İzmir'in en riskli %10'luk orman, maki ve çayır alanına (${sayi(top.en_riskli_alan_km2)} km²) yakın oturan kişi ve bina sayılır.`,
        `Fires mostly reach homes through wind-blown embers. This counts the people and buildings near the riskiest 10% of İzmir's forest, shrub and grassland (${sayi(top.en_riskli_alan_km2)} km²).`)}</p>
      <span class="alan-baslik">${T('Uzaklık', 'Distance')}</span>
      ${secimHtml('mesafe', [[200, '200 m'], [500, '500 m']], mesafe)}
      ${sayiKutulari([
        [sayi(top[`nufus_${mesafe}m`]), T(`kişi (İzmir nüfusunun ${yuzde(top[`nufus_${mesafe}m`] / top.nufus, 1)})`, `people (${yuzde(top[`nufus_${mesafe}m`] / top.nufus, 1)} of İzmir)`)],
        [sayi(top[`bina_${mesafe}m`]), T(`bina (İzmir'deki binaların ${yuzde(top[`bina_${mesafe}m`] / top.bina, 1)})`, `buildings (${yuzde(top[`bina_${mesafe}m`] / top.bina, 1)} of İzmir's)`)],
      ])}
      ${secimKutusu()}
      <div class="kutu not kucuk">${T('<b>Yazın sayı çok daha yüksek.</b> Nüfus verisi orada yaşayanları sayar. Çeşme, Urla, Karaburun ve Seferihisar\'da 1000 kişiye 600–1300 bina düşüyor (kent merkezinde 35–115); bunların çoğu yazlık. Yangın mevsimi, yazlıkların dolu olduğu aylardır.',
        '<b>In summer the number is much higher.</b> Population counts residents. In Çeşme, Urla, Karaburun and Seferihisar there are 600–1,300 buildings per 1,000 residents (35–115 in the city centre), mostly holiday homes. Fire season is when they are full.')}</div>
      <h3>${T(`İlçeler (${mesafe} m içinde oturan kişi)`, `Districts (people within ${mesafe} m)`)}</h3>
      <ul class="liste kaydir">${sirali.map((p) => `
        <li role="button" tabindex="0" data-ilce="${kacis(p.ad)}" class="${p.ad === secili ? 'secili' : ''}">
          <b>${kacis(p.ad)}</b> · ${sayi(p[`nufus_${mesafe}m`])} ${T('kişi', 'people')}, ${sayi(p[`bina_${mesafe}m`])} ${T('bina', 'buildings')}
          <span class="soluk">· ${T('ilçenin', 'of district')} ${yuzde(p[`nufus_${mesafe}m`] / Math.max(1, p.nufus), 1)}</span></li>`).join('')}
      </ul>
      <p class="kucuk">${T('Bina: Microsoft uydu bina izleri. Nüfus: WorldPop 2025 tahmini (İzmir toplamı TÜİK ile uyumlu). OpenStreetMap İzmir\'de çok eksik olduğu için bina sayısında kullanılmadı.',
        'Buildings: Microsoft satellite building footprints. Population: WorldPop 2025 estimate (İzmir total matches TurkStat). OpenStreetMap is too incomplete in İzmir for building counts.')}</p>`;
  }

  return {
    id: 'etki',
    baslik: () => T('Etki', 'Exposure'),
    goster(kap) {
      icerik = kap;
      harita.riskGoster(GUNCEL_RISK);
      ilceKatmani.addTo(h);
      secimDinle(kap, (grup, deger) => { if (grup === 'mesafe') { mesafe = Number(deger); ciz(); } });
      listeDinle(kap, 'data-ilce', sec);
      ciz();
    },
    gizle() {
      if (secili) katmanlar.get(secili)?.setStyle(NORMAL);
      secili = null;
      h.removeLayer(ilceKatmani);
      icerik = null;
    },
    ciz,
    lejant: () => riskLejanti(site.siniflar, T('Yangın riski sırası', 'Wildfire risk rank'),
      T('İzmir\'in orman, maki ve çayır alanı içinde', 'within İzmir\'s forest, shrub and grassland'))
      + lejantOgesi('#64748b', T('İlçe sınırı', 'District boundary'), 'cizgi')
      + lejantOgesi('#1d4ed8', T('Seçili ilçe', 'Selected district'), 'cizgi'),
  };
}
