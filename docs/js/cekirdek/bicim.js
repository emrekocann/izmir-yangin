// Metin biçimleme ve küçük arayüz parçaları.
import { T, sayi, aktifDil } from './dil.js';

export const kacis = (metin) => String(metin).replace(/[&<>"']/g,
  (k) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[k]));

/** 0.234 → "%23" (tr) / "23%" (en) */
export const yuzde = (oran, kesir = 0) => (aktifDil() === 'tr' ? `%${sayi(oran * 100, kesir)}` : `${sayi(oran * 100, kesir)}%`);

/** 2024-08-14 → "14 Ağustos 2024" / "14 August 2024" */
export const tarih = (gun) => new Date(`${gun}T12:00:00`).toLocaleDateString(
  aktifDil() === 'tr' ? 'tr-TR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric' });

/** Düğme grubu HTML'i. Tıklama, kapsayıcıda data-secim ile yakalanır. */
export function secimHtml(grup, secenekler, secili) {
  return `<span class="secim" role="group">${secenekler.map(([deger, etiket]) =>
    `<button type="button" data-secim="${kacis(grup)}" data-deger="${kacis(deger)}"
       class="${String(deger) === String(secili) ? 'secili' : ''}" aria-pressed="${String(deger) === String(secili)}">${kacis(etiket)}</button>`).join('')}</span>`;
}

/** Kapsayıcıdaki data-secim düğmelerine tıklamayı dinler: islev(grup, değer). */
export function secimDinle(kapsayici, islev) {
  kapsayici.addEventListener('click', (olay) => {
    const dugme = olay.target.closest('[data-secim]');
    if (dugme && kapsayici.contains(dugme)) islev(dugme.dataset.secim, dugme.dataset.deger);
  });
}

/** Listede `ozellik` taşıyan öğeye tıklanınca ya da Enter'a basılınca islev(özelliğin değeri). */
export function listeDinle(kapsayici, ozellik, islev) {
  const sec = (olay) => {
    const oge = olay.target.closest(`[${ozellik}]`);
    if (oge && (olay.type === 'click' || olay.key === 'Enter')) islev(oge.getAttribute(ozellik));
  };
  kapsayici.addEventListener('click', sec);
  kapsayici.addEventListener('keydown', sec);
}

export const sayiKutulari = (ogeler) => `<div class="sayilar">${ogeler.map(([deger, etiket]) =>
  `<div><b>${deger}</b><span>${etiket}</span></div>`).join('')}</div>`;

export const lejantOgesi = (renk, etiket, bicim = 'kare') =>
  `<span class="lej"><i class="${bicim}" style="--renk:${renk}"></i>${etiket}</span>`;

/** Risk sınıflarının lejantı (site.siniflar); başlık, neyin ölçüldüğünü söyler. */
export const riskLejanti = (siniflar, baslik, alt) =>
  `<span class="lej-baslik">${baslik}</span><span class="lej-alt">${alt}</span>` +
  siniflar.map((s) => lejantOgesi(s.renk, T(s.tr, s.en))).join('');
