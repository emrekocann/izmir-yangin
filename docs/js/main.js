// Uygulamanın girişi: veriyi yükler, haritayı kurar, sekmeleri yönetir.
// Düzen İzmir sel senaryosu sitesiyle aynıdır.
//
//   sekme = { id, baslik(), goster(icerikOgesi), gizle(), ciz(), lejant() }
import { ilkDil, dilAyarla, aktifDil, dilDegisince, T } from './cekirdek/dil.js';
import { veriYukle } from './cekirdek/veri.js';
import { haritaKur } from './cekirdek/harita.js';
import { hakkindaKur } from './hakkinda.js';
import { riskSekmesi } from './sekmeler/risk.js';
import { etkiSekmesi } from './sekmeler/etki.js';
import { sinamaSekmesi } from './sekmeler/sinama.js';

const SEKMELER = [riskSekmesi, etkiSekmesi, sinamaSekmesi];
const oge = (kimlik) => document.getElementById(kimlik);

async function baslat() {
  ilkDil();
  const panel = oge('panel'), govde = oge('panel-govde'), lejant = oge('lejant'), sekmeCubugu = oge('sekmeler');

  let veri;
  try {
    veri = await veriYukle();
  } catch (hata) {
    console.error(hata);
    govde.innerHTML = '<p class="kutu kotu">Veri yüklenemedi / Data failed to load.</p>';
    return;
  }

  const harita = haritaKur(oge('harita'), panel, veri.site);
  const hakkinda = hakkindaKur(oge('hakkinda'), veri);
  const sekmeler = SEKMELER.map((kur) => kur({ ...veri, harita }));
  let aktif = null;

  let lejantAcik = !matchMedia('(max-width: 720px)').matches;
  const lejantCiz = () => {
    const ic = aktif ? aktif.lejant() : '';
    lejant.classList.toggle('kapali', !lejantAcik);
    lejant.innerHTML = ic && `<button type="button" class="lejant-dugme" aria-expanded="${lejantAcik}">${T('Lejant', 'Legend')}</button><div class="lejant-ic">${ic}</div>`;
  };
  lejant.addEventListener('click', (olay) => {
    if (!olay.target.closest('.lejant-dugme')) return;
    lejantAcik = !lejantAcik;
    lejantCiz();
  });

  function sekmeDugmeleri() {
    sekmeCubugu.innerHTML = sekmeler.map((s) =>
      `<button type="button" role="tab" data-sekme="${s.id}" aria-selected="${s === aktif}">${s.baslik()}</button>`).join('');
  }

  function ac(kimlik) {
    const yeni = sekmeler.find((s) => s.id === kimlik) || sekmeler[0];
    if (yeni === aktif) return;
    if (aktif) aktif.gizle();
    aktif = yeni;
    const icerik = document.createElement('div');
    govde.replaceChildren(icerik);
    govde.scrollTop = 0;
    panel.classList.remove('kapali');
    aktif.goster(icerik);
    sekmeDugmeleri();
    lejantCiz();
    history.replaceState(null, '', `#${aktif.id}`);
  }

  sekmeCubugu.addEventListener('click', (olay) => {
    const dugme = olay.target.closest('[data-sekme]');
    if (dugme) ac(dugme.dataset.sekme);
  });
  window.addEventListener('hashchange', () => ac(location.hash.slice(1)));
  govde.addEventListener('click', () => queueMicrotask(lejantCiz));
  govde.addEventListener('change', () => queueMicrotask(lejantCiz));

  oge('panel-kapat').addEventListener('click', () => panel.classList.toggle('kapali'));
  oge('dil').addEventListener('click', () => dilAyarla(aktifDil() === 'tr' ? 'en' : 'tr'));
  document.addEventListener('click', (olay) => {
    const dugme = olay.target.closest('[data-hakkinda]');
    if (dugme) hakkinda.ac(dugme.dataset.hakkinda);
  });

  const dilUygula = () => {
    oge('dil').textContent = aktifDil() === 'tr' ? 'EN' : 'TR';
    document.title = T('İzmir orman yangını risk haritası — önce nereye?', 'İzmir wildfire risk map — where first?');
    sekmeDugmeleri();
    hakkinda.doldur();
    if (aktif) { aktif.ciz(); lejantCiz(); }
  };
  dilDegisince(dilUygula);
  dilUygula();

  const dogrudanSekme = location.hash.length > 1;
  ac(location.hash.slice(1));
  let gorulmus = false;
  try {
    gorulmus = localStorage.getItem('yangin-hakkinda-goruldu') === '1';
    localStorage.setItem('yangin-hakkinda-goruldu', '1');
  } catch (hata) { /* gizli pencere: yok say */ }
  if (!gorulmus && !dogrudanSekme) hakkinda.ac();
}

baslat();
