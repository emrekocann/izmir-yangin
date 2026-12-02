// Sınama sekmesi: model yalnız 2019–2023 yangınlarıyla eğitildi. Harita o günkü
// bilgiyle (bir önceki yazın yeşilliği) çizildi; üstünde o yıl gerçekten yanan alanlar.
import { T, sayi } from '../cekirdek/dil.js';
import { sinamaRiski } from '../cekirdek/veri.js';
import { lejantOgesi, riskLejanti, sayiKutulari, secimDinle, secimHtml, yuzde } from '../cekirdek/bicim.js';
import { YANGIN_STILI, yanginPenceresi } from './risk.js';

const ICERI = ['Manisa', 'Uşak', 'Denizli', 'Kütahya'];

export function sinamaSekmesi({ site, yanginlar, harita }) {
  const h = harita.harita;
  let icerik = null, yil = '2025';
  const katman = L.geoJSON(null, {
    style: { ...YANGIN_STILI, weight: 1.8 },
    onEachFeature: (o, k) => k.bindPopup(() => yanginPenceresi(o.properties)),
  });
  const m = site.model;

  function yanginlariGoster() {
    katman.clearLayers();
    katman.addData({ type: 'FeatureCollection', features: yanginlar.features.filter((f) => String(f.properties.yil) === yil) });
  }

  function ciz() {
    if (!icerik) return;
    const z = m.zamansal[yil];
    const ic = ICERI.filter((il) => il in z.il_bazinda_ust10)
      .map((il) => `${il} ${yuzde(z.il_bazinda_ust10[il])}`).join(', ');
    const satir = (ad, k) => {
      const c = m.capraz[k];
      return `<tr><td>${ad}</td><td class="s"><b>${yuzde(c.ikisi.ust10)}</b></td><td class="s">${yuzde(c.lr.ust10)}</td><td class="s">${yuzde(c.lgb.ust10)}</td></tr>`;
    };
    icerik.innerHTML = `
      <h2>${T('Model geleceği ne kadar bildi?', 'How well did the model predict the future?')}</h2>
      <p>${T(`Model yalnız 2019–2023 yangınlarıyla eğitildi. Harita, ${Number(yil) - 1} yazı sonunda bilinenle çizildi. Siyah çizgiler ${yil}'te gerçekten yanan alanlar.`,
        `The model was trained on 2019–2023 fires only. The map uses what was known at the end of summer ${Number(yil) - 1}. Black outlines are the areas that actually burned in ${yil}.`)}</p>
      ${secimHtml('yil', [['2024', '2024'], ['2025', '2025']], yil)}
      ${sayiKutulari([
        [yuzde(z.izmir_ust10), T(`İzmir'de yanan alanın bu kadarı haritanın en riskli %10'unun içindeydi`, `of İzmir's burned area lay in the map's riskiest 10%`)],
        [yuzde(z.izmir_ust20), T('en riskli %20 için aynı oran', 'the same for the riskiest 20%')],
        ['%10', T('rastgele bir harita', 'a random map')],
        [yuzde(z.ust10_yalniz_agac), T('yalnız "en ağaçlık yerler" (Ege geneli)', 'just "the most wooded places" (Aegean-wide)')],
      ])}
      <div class="kutu iyi">${T(`<b>İzmir yangınlarını iyi tanıyor.</b> Ege'nin 8 ili birlikte sıralanınca, İzmir'de yanan alanın ${yuzde(z.il_bazinda_ust10['İzmir'])} kadarı Ege'nin en riskli %10'unun içindeydi.`,
        `<b>It recognises İzmir's fires well.</b> Ranked across all 8 Aegean provinces, ${yuzde(z.il_bazinda_ust10['İzmir'])} of İzmir's burned area lay in the Aegean's riskiest 10%.`)}</div>
      <div class="kutu kotu">${T(`<b>İç bölgede zayıf.</b> Aynı oran ${ic}. Model kıyı kuşağını riskli buluyor; iç bölgedeki yangınların kendine özgü nedenlerini bu veriyle ayırt edemiyor.`,
        `<b>Weak inland.</b> The same share is ${ic}. The model flags the coastal belt; it cannot tell apart the specific causes of inland fires with this data.`)}</div>
      <h3>${T('Hiç görmediği bölgelerde (2019–2023)', 'In regions it never saw (2019–2023)')}</h3>
      <p class="kucuk">${T(`Ege, ${sayi(m.blok_km)} km'lik bloklara bölündü; model her seferinde bir grup bloğu hiç görmeden tahmin etti. Tablo: en riskli %10'luk alanın yanan alanın ne kadarını içerdiği.`,
        `The Aegean was split into ${sayi(m.blok_km)} km blocks; each time the model predicted a group of blocks it never saw. Table: share of burned area inside the riskiest 10%.`)}</p>
      <div class="tablo-sar"><table>
        <tr><th>${T('Bölme', 'Split')}</th><th class="s">${T('Birleşik', 'Combined')}</th><th class="s">${T('Lojistik', 'Logistic')}</th><th class="s">LightGBM</th></tr>
        ${satir(T('10 km blok', '10 km blocks'), 'blok_10km')}
        ${satir(T('25 km blok', '25 km blocks'), 'blok_25km')}
        ${satir(T('50 km blok', '50 km blocks'), 'blok_50km')}
        ${satir(T('Rastgele (yanıltıcı)', 'Random (misleading)'), 'rastgele')}
      </table></div>
      <p class="kucuk">${T('Rastgele bölmede sonuç şişer: yan yana kareler hem eğitimde hem sınavda olur, model ezberlediğini "bilir". Karmaşık LightGBM uzak bölgelerde daha çok düşüyor; ikisinin ortalaması her durumda en iyi ya da en iyiye eşit.',
        'Random splits inflate the score: neighbouring cells end up in both training and test, so the model "knows" what it memorised. The complex LightGBM drops most in distant regions; the average of both is best or tied in every case.')}</p>`;
  }

  return {
    id: 'sinama',
    baslik: () => T('Sınama', 'Test'),
    goster(kap) {
      icerik = kap;
      harita.riskGoster(sinamaRiski(yil));
      yanginlariGoster();
      katman.addTo(h);
      secimDinle(kap, (grup, deger) => {
        if (grup !== 'yil') return;
        yil = deger;
        harita.riskGoster(sinamaRiski(yil));
        yanginlariGoster();
        ciz();
      });
      ciz();
    },
    gizle() { h.removeLayer(katman); icerik = null; },
    ciz,
    lejant: () => riskLejanti(site.siniflar, T(`${yil} öncesi risk sırası`, `Risk rank before ${yil}`),
      T('2019–2023 yangınlarıyla eğitilmiş model', 'model trained on 2019–2023 fires'))
      + lejantOgesi('#1f2937', T(`${yil}'te yanan alan`, `Burned in ${yil}`), 'cizgi'),
  };
}
