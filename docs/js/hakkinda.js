// "Hakkında" penceresi. Metin index.html'de durur; sayılar site.json'dan
// doldurulur (data-doldur), böylece model yeniden üretilince metin de güncellenir.
import { sayi } from './cekirdek/dil.js';
import { yuzde } from './cekirdek/bicim.js';

export function hakkindaKur(pencere, { site }) {
  function doldur() {
    const m = site.model, z4 = m.zamansal['2024'], z5 = m.zamansal['2025'], c = m.capraz, e = site.etki.toplam;
    const mesafe = site.etki.ana_mesafe_m;
    const degerler = {
      'egitim-yangin': sayi(m.egitim_yangin),
      'son-yangin': sayi(m.son_egitim_yangin),
      'alan-km2': sayi(m.model_alani_km2),
      'izmir-km2': sayi(m.izmir_dogal_alan_km2),
      'blok-km': sayi(m.blok_km),
      'menzil-km': sayi(m.variogram_menzil_km),
      'blok10': yuzde(c.blok_10km.ikisi.ust10),
      'blok25': yuzde(c.blok_25km.ikisi.ust10),
      'blok50': yuzde(c.blok_50km.ikisi.ust10),
      'rastgele': yuzde(c.rastgele.ikisi.ust10),
      'z4-ege': yuzde(z4.ust10), 'z5-ege': yuzde(z5.ust10),
      'z4-izmir': yuzde(z4.izmir_ust10), 'z5-izmir': yuzde(z5.izmir_ust10),
      'z4-agac': yuzde(z4.ust10_yalniz_agac), 'z5-agac': yuzde(z5.ust10_yalniz_agac),
      'riskli-km2': sayi(e.en_riskli_alan_km2),
      'kisi': sayi(e[`nufus_${mesafe}m`]), 'bina': sayi(e[`bina_${mesafe}m`]),
      'mesafe': sayi(mesafe),
    };
    pencere.querySelectorAll('[data-doldur]').forEach((oge) => {
      if (oge.dataset.doldur in degerler) oge.textContent = degerler[oge.dataset.doldur];
    });
  }

  pencere.querySelector('[data-kapat]').addEventListener('click', () => pencere.close());
  pencere.addEventListener('click', (olay) => { if (olay.target === pencere) pencere.close(); });
  pencere.addEventListener('click', (olay) => {
    const bag = olay.target.closest('a[href^="#hk-"]');
    if (!bag) return;
    olay.preventDefault();
    pencere.querySelector(bag.getAttribute('href'))?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  doldur();

  return {
    doldur,
    ac(bolum) {
      if (!pencere.open) pencere.showModal();
      const hedef = bolum && pencere.querySelector(`#hk-${bolum}`);
      if (hedef) hedef.scrollIntoView({ block: 'start' });
      else pencere.querySelector('.hk-govde').scrollTop = 0;
    },
  };
}
