// Risk sekmesi: güncel İzmir yangın risk haritası; tıklanan karenin sırası ve
// riski en çok artıran etken grubu. İsteğe bağlı: geçmiş yangınlar.
import { T, sayi } from '../cekirdek/dil.js';
import { GUNCEL_RISK } from '../cekirdek/veri.js';
import { kacis, lejantOgesi, riskLejanti, sayiKutulari, tarih, yuzde } from '../cekirdek/bicim.js';

export const NEDEN_ACIKLAMA = [
  ['Yükseklik, eğim, güneye bakma ve sırt ya da vadi konumu. Riskli yerlerde bu çoğunlukla alçak, kıyıya yakın tepeler demek.',
    'Elevation, slope, south-facing aspect and ridge or valley position. In risky places this mostly means low hills near the coast.'],
  ['Ağaçlık, maki ve çayır payı: yanacak bitkinin türü.', 'Share of trees, shrubland and grassland: the type of fuel.'],
  ['Yaz sıcaklığı, en kuru ayın kuruluğu, yağış ve rüzgâr (uzun dönem ortalaması).',
    'Summer heat, dryness of the driest month, rainfall and wind (long-term averages).'],
  ['Yola, toprak yola, elektrik hattına, yerleşime ve tarlaya uzaklık: insanın yangını başlatabileceği yerlere yakınlık.',
    'Distance to roads, dirt tracks, power lines, settlements and farmland: how close people who can start a fire are.'],
  ['Geçen yazın uydudan ölçülen yeşilliği: yanacak bitkinin miktarı.', 'Last summer\'s greenness measured from satellite: the amount of fuel.'],
];

export const YANGIN_STILI = { color: '#1f2937', weight: 1.4, fill: true, fillOpacity: 0, dashArray: null };

/** Yangın poligonu açılır penceresi. */
export const yanginPenceresi = (p) =>
  `<b>${tarih(p.tarih)}</b><br>${sayi(p.alan_ha)} ${T('hektar', 'hectares')}<br><span class="soluk">${T('EFFIS uydu kaydı', 'EFFIS satellite record')}</span>`;

export function riskSekmesi({ site, yanginlar, harita }) {
  const h = harita.harita;
  let icerik = null, isaret = null, sorgu = null, gecmisAcik = false;
  const gecmis = L.geoJSON(yanginlar, { style: YANGIN_STILI, onEachFeature: (o, k) => k.bindPopup(() => yanginPenceresi(o.properties)) });
  const m = site.model, e = site.etki.toplam;
  const riskliKm2 = e.en_riskli_alan_km2;

  function sorguHtml() {
    if (!sorgu) {
      return `<div class="kutu not"><b>${T('Haritada bir yere tıklayın', 'Click anywhere on the map')}</b><br>
        ${T('O 100 m\'lik karenin risk sırasını ve riski en çok neyin artırdığını görün.', 'See that 100 m cell\'s risk rank and what raises its risk most.')}</div>`;
    }
    if (!sorgu.deger) {
      return `<div class="kutu not">${T('Bu nokta orman, maki ya da çayır değil (tarla, yerleşim, su) veya İzmir dışında. Risk yalnız doğal bitki örtüsü için hesaplandı.',
        'This point is not forest, shrubland or grassland (farmland, built-up, water) or lies outside İzmir. Risk is computed for natural vegetation only.')}</div>`;
    }
    const { sira, neden, ege } = sorgu.deger;
    const ust = 100 - sira;
    const grup = site.gruplar[neden];
    const nedenHtml = sira >= 70
      ? `<p><b>${T('Riski en çok artıran', 'What raises the risk most')}:</b> ${kacis(T(grup.tr, grup.en))}</p>
         <p class="kucuk">${T(...NEDEN_ACIKLAMA[neden])}</p>` : '';
    return `<div class="kutu ${sira >= 90 ? 'kotu' : 'not'}">
      <p><b>${T(`İzmir'in orman, maki ve çayır alanında en riskli ilk ${yuzde(ust / 100)} içinde`,
        `Among the riskiest ${yuzde(ust / 100)} of İzmir's forest, shrub and grassland`)}</b></p>
      <p class="kucuk">${T(`Ege'nin 8 ili birlikte sıralanınca: en riskli ilk ${yuzde((100 - ege) / 100)} içinde`,
        `Ranked across all 8 Aegean provinces: among the riskiest ${yuzde((100 - ege) / 100)}`)}</p>
      ${nedenHtml}</div>`;
  }

  function ciz() {
    if (!icerik) return;
    icerik.innerHTML = `
      <h2>${T('İzmir\'de orman yangını riski nerede yüksek?', 'Where is wildfire risk high in İzmir?')}</h2>
      <p>${T(`Harita, İzmir'deki orman, maki ve çayırlık alanı (${sayi(m.izmir_dogal_alan_km2)} km²) yangın riskine göre sıralar. Kırmızı yerler, 2019–2025'te Ege'de yanan ${sayi(m.son_egitim_yangin)} büyük yangının çıktığı yerlere en çok benzeyen yerlerdir.`,
        `The map ranks İzmir's forest, shrubland and grassland (${sayi(m.izmir_dogal_alan_km2)} km²) by wildfire risk. Red areas are the places most similar to where ${sayi(m.son_egitim_yangin)} large Aegean fires burned in 2019–2025.`)}</p>
      ${sayiKutulari([
        [`${sayi(riskliKm2)} km²`, T('en riskli %10\'luk alan', 'riskiest 10% of the area')],
        [sayi(e[`nufus_${site.etki.ana_mesafe_m}m`]), T(`kişi bu alana ${site.etki.ana_mesafe_m} m'den yakın oturuyor`, `people live within ${site.etki.ana_mesafe_m} m of it`)],
      ])}
      ${sorguHtml()}
      <label class="bosluk-ust" style="display:flex;gap:8px;align-items:center;cursor:pointer">
        <input type="checkbox" data-gecmis ${gecmisAcik ? 'checked' : ''}>
        ${T('Geçmiş yangınları göster (2017–2025)', 'Show past fires (2017–2025)')}</label>
      <h3>${T('Bu harita ne demek değil', 'What this map does not say')}</h3>
      <ul>
        <li>${T('Yangının <b>ne zaman</b> çıkacağını söylemez. Günlük yangın tehlikesi OGM ve EFFIS tarafından yayımlanır.', 'It does not say <b>when</b> a fire will start. Daily fire danger is published by the forestry service (OGM) and EFFIS.')}</li>
        <li>${T('Açık renkli yerler güvenli değildir; yalnız İzmir\'in içinde sırada daha geridedir.', 'Light areas are not safe; they only rank lower within İzmir.')}</li>
        <li>${T('2024–2025\'te yanan yerler şimdi düşük görünür: yanacak bitki büyük ölçüde gitti.', 'Areas burned in 2024–2025 now look low: most of the fuel is gone.')}</li>
      </ul>
      <p class="kucuk">${T('Model nasıl sınandı?', 'How was the model tested?')} <a href="#sinama">${T('Sınama sekmesi', 'Test tab')}</a> ·
        <button type="button" class="baglanti" data-hakkinda="yontem">${T('Yöntem', 'Method')}</button></p>`;
  }

  async function tikla(olay) {
    const deger = await harita.riskSorgu(olay.latlng);
    sorgu = { deger };
    if (isaret) h.removeLayer(isaret);
    isaret = L.circleMarker(olay.latlng, { radius: 7, color: '#fff', weight: 2, fillColor: '#1d4ed8', fillOpacity: 1 }).addTo(h);
    ciz();
  }

  return {
    id: 'risk',
    baslik: () => T('Risk', 'Risk'),
    goster(kap) {
      icerik = kap;
      harita.riskGoster(GUNCEL_RISK);
      if (gecmisAcik) gecmis.addTo(h);
      h.on('click', tikla);
      kap.addEventListener('change', (olay) => {
        if (!olay.target.matches('[data-gecmis]')) return;
        gecmisAcik = olay.target.checked;
        if (gecmisAcik) gecmis.addTo(h); else h.removeLayer(gecmis);
      });
      ciz();
    },
    gizle() {
      h.off('click', tikla);
      h.removeLayer(gecmis);
      if (isaret) h.removeLayer(isaret);
      isaret = null; sorgu = null; icerik = null;
    },
    ciz,
    lejant: () => riskLejanti(site.siniflar, T('Yangın riski sırası', 'Wildfire risk rank'),
      T('İzmir\'in orman, maki ve çayır alanı içinde', 'within İzmir\'s forest, shrub and grassland'))
      + (gecmisAcik ? lejantOgesi('#1f2937', T('Geçmiş yangın (2017–2025)', 'Past fire (2017–2025)'), 'cizgi') : ''),
  };
}
