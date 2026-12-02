// Tek harita ve ortak katmanlar. Sekmeler haritayı buradaki işlevlerle kullanır:
// risk görüntüsü, il sınırı, tıklanan noktanın risk değeri, panele göre sığdırma.
import { IL_SINIRI, RISK_VERISI, jsonOku } from './veri.js';

const ESRI = 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas';
const ATIF = 'Tiles © Esri — Esri, HERE, Garmin, © OpenStreetMap contributors';
const DAR_EKRAN = 720;        // css/app.css'teki mobil kırılımıyla aynı
const EN_KUCUK_KOPYA = 256;   // küçük kopya zinciri bu boyutun altına inmez (piksel)

/* Risk görüntüsü (≈2000×1760 piksel, Web Mercator) tek parça olarak haritaya
   konursa her yakınlaştırmada tarayıcı tamamını yeniden ölçekler ve harita
   takılır. Görüntü bir kez çözülür, her harita karosu yalnız kendi parçasını
   tuvale çizer (İzmir sel senaryosu sitesindeki su katmanıyla aynı yöntem).
   Uzaklaşınca karo, ölçeğine en yakın yarıya yarıya küçültülmüş kopyadan çizilir. */
function kucukKopyalar(resim) {
  const kopyalar = [resim];
  let onceki = resim, en = resim.naturalWidth, boy = resim.naturalHeight;
  while (Math.max(en, boy) / 2 >= EN_KUCUK_KOPYA) {
    en = Math.round(en / 2); boy = Math.round(boy / 2);
    const tuval = document.createElement('canvas');
    tuval.width = en; tuval.height = boy;
    const cizim = tuval.getContext('2d');
    cizim.imageSmoothingQuality = 'high';
    cizim.drawImage(onceki, 0, 0, en, boy);
    kopyalar.push(tuval);
    onceki = tuval;
  }
  return kopyalar;
}

const GorselKatman = L.GridLayer.extend({
  initialize(sinir, secenek) {
    this._sinir = L.latLngBounds(sinir);
    this._kopyalar = null;
    this._onbellek = new Map();
    L.setOptions(this, secenek);
  },
  setUrl(url) {
    if (url === this._url) return;
    this._url = url;
    const hazir = this._onbellek.get(url);
    if (hazir) { this._kopyalar = hazir; this.redraw(); return; }
    const resim = new Image();
    resim.onload = () => {
      const kopyalar = kucukKopyalar(resim);
      this._onbellek.set(url, kopyalar);
      if (this._url === url) { this._kopyalar = kopyalar; this.redraw(); }
    };
    resim.src = url;
  },
  createTile(karo) {
    const boy = this.getTileSize();
    const tuval = document.createElement('canvas');
    tuval.width = boy.x; tuval.height = boy.y;
    if (!this._kopyalar) return tuval;
    const kb = this._map.project(this._sinir.getNorthWest(), karo.z);
    const gd = this._map.project(this._sinir.getSouthEast(), karo.z);
    const tam = this._kopyalar[0];
    const kat = Math.min(this._kopyalar.length - 1,
      Math.max(0, Math.floor(Math.log2(tam.naturalWidth / (gd.x - kb.x)))));
    const resim = this._kopyalar[kat];
    const ox = resim.width / (gd.x - kb.x);
    const oy = resim.height / (gd.y - kb.y);
    const PAY = 2, kx = karo.x * boy.x, ky = karo.y * boy.y;
    const x0 = Math.max(kx - PAY, kb.x), x1 = Math.min(kx + boy.x + PAY, gd.x);
    const y0 = Math.max(ky - PAY, kb.y), y1 = Math.min(ky + boy.y + PAY, gd.y);
    if (x1 <= x0 || y1 <= y0) return tuval;
    const cizim = tuval.getContext('2d');
    cizim.imageSmoothingEnabled = ox > 1;     // uzaklaşınca yumuşat, yakınlaşınca 100 m kareler net kalsın
    cizim.drawImage(resim, (x0 - kb.x) * ox, (y0 - kb.y) * oy, (x1 - x0) * ox, (y1 - y0) * oy,
      x0 - kx, y0 - ky, x1 - x0, y1 - y0);
    return tuval;
  },
  /* Leaflet uzaklaşma canlandırmasının başında yalnız eski görünüm kadar karo
     hazırlar: risk görüntüsü ekran kenarına yakın düz bir çizgide biter. Karo
     yerel çizim, ucuz: varılacak görünümün tamamı baştan çizilsin. */
  _getTiledPixelBounds(merkez) {
    const h = this._map;
    const zoom = h._animatingZoom ? h._animateToZoom : h.getZoom();
    const yari = h.getSize().divideBy(2 * h.getZoomScale(zoom, this._tileZoom));
    const orta = h.project(merkez, this._tileZoom).floor();
    return L.bounds(orta.subtract(yari), orta.add(yari));
  },
});

/* İl sınırı poligon değil kenar çizgisi olarak çizilir: Leaflet'in poligon
   kırpması kaydırırken ekranda düz "sınır" çizgileri bırakır. */
export function kenarCizgileri(geo) {
  const halkalar = [];
  for (const oge of geo.features) {
    const g = oge.geometry;
    const poligonlar = g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : [];
    for (const p of poligonlar) halkalar.push(...p);
  }
  return { type: 'Feature', properties: {}, geometry: { type: 'MultiLineString', coordinates: halkalar } };
}

/** Kodlu risk görüntüsü (R: İzmir içi sıra, G: neden grubu, B: Ege içi sıra, A: alan içi mi). */
async function riskVerisiOku() {
  const yanit = await fetch(RISK_VERISI, { cache: 'no-cache' });
  if (!yanit.ok) throw new Error(`${RISK_VERISI}: ${yanit.status}`);
  // renk dönüşümü ve alfa ön çarpımı kapalı: piksel değerleri veri olarak birebir okunur
  const resim = await createImageBitmap(await yanit.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
  const tuval = document.createElement('canvas');
  tuval.width = resim.width; tuval.height = resim.height;
  const cizim = tuval.getContext('2d', { willReadFrequently: true });
  cizim.drawImage(resim, 0, 0);
  return { en: resim.width, boy: resim.height, piksel: cizim.getImageData(0, 0, resim.width, resim.height).data };
}

/**
 * Haritayı kurar. Dönüş:
 *   harita              Leaflet haritası (sekmeler kendi katmanlarını ekler)
 *   riskGoster(url)     risk görüntüsünü gösterir; null → gizle
 *   riskSorgu(latlng)   o noktanın { sira, neden, ege } değeri; alan dışıysa null (Promise)
 *   sigdir(sinir, enCokYakin)  görünümü panelin örtmediği alana sığdırır
 *   ilGorunumu()        bütün il
 */
export function haritaKur(kapsayici, panel, site) {
  const harita = L.map(kapsayici, { zoomControl: false, minZoom: 7, maxZoom: 17, zoomSnap: 0.25, fadeAnimation: false });
  L.control.zoom({ position: 'topright' }).addTo(harita);
  const altlik = `${ESRI}/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}`;
  /* Uzaklaşırken boşluk kalmasın diye kaba bir yedek altlık (z8) alttan görünür.
     Yalnız il ölçeğine yakın kullanılır: yakında 10 kattan fazla büyüyüp kıyı ve
     ilçe çizgilerini, net karolar gelene kadar bulanık gösteriyordu. */
  const YEDEK_SON = 9.75;
  const yedek = L.tileLayer(altlik, { maxNativeZoom: 8, maxZoom: YEDEK_SON, zIndex: 0 }).addTo(harita);
  // flyTo boyunca Leaflet eski karoları silmez: eşik aşılınca yedek hemen gizlenir
  const yedekAyarla = () => {
    const kap = yedek.getContainer();     // harita ilk konumlanana kadar katman kutusu yok
    if (kap) kap.style.visibility = harita.getZoom() > YEDEK_SON ? 'hidden' : '';
  };
  harita.on('zoom zoomend', yedekAyarla);
  L.tileLayer(altlik, { maxNativeZoom: 16, maxZoom: 17, attribution: ATIF }).addTo(harita);
  const etiketPani = harita.createPane('etiket');
  etiketPani.style.zIndex = 450;
  etiketPani.style.pointerEvents = 'none';
  etiketPani.style.transition = 'opacity .3s';
  const etiket = L.tileLayer(`${ESRI}/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}`,
    { maxNativeZoom: 16, maxZoom: 17, pane: 'etiket' }).addTo(harita);
  /* Yakınlaşınca Leaflet eski ölçeğin yer adı karolarını büyütür: yazılar bir an
     dev puntoyla görünür. Yer adları yakınlaşma boyunca gizlenir, yeni ölçeğin
     karoları inince geri gelir. */
  /* flyTo boyunca Leaflet çizgileri (il sınırı, ilçeler, geçmiş yangınlar) yeniden
     çizmez, resim gibi büyütür: kıyı boyunca sınır kalın ve bulanık görünür.
     Uçuşun her adımında çizgiler yeni ölçekte yeniden çizilir. (Fare tekerleği
     yakınlaşması CSS ile canlanır ve 'zoom' olayını yalnız sonunda verir.) */
  harita.on('zoom', () => harita.eachLayer((k) => { if (k instanceof L.Renderer && k._map) k._reset(); }));

  let yakinlasiyor = false;
  const etiketGoster = () => { if (!yakinlasiyor && !etiket.isLoading()) etiketPani.style.opacity = 1; };
  harita.on('zoomstart', () => { yakinlasiyor = true; etiketPani.style.opacity = 0; });
  harita.on('zoomend', () => { yakinlasiyor = false; setTimeout(etiketGoster, 0); });
  etiket.on('load', etiketGoster);

  const gorselSinir = L.latLngBounds(site.sinir);
  let ilSiniri = gorselSinir;
  jsonOku(IL_SINIRI).then((geo) => {
    const cizgi = L.geoJSON(kenarCizgileri(geo), { style: { color: '#475569', weight: 1.2 }, interactive: false }).addTo(harita);
    ilSiniri = cizgi.getBounds();
  }).catch((hata) => console.warn('İl sınırı yüklenemedi:', hata));

  const risk = new GorselKatman(site.sinir, { opacity: 0.82, zIndex: 2, updateWhenZooming: false, keepBuffer: 1 });
  let riskVerisi = null;

  function dolgu() {
    const kutu = panel.getBoundingClientRect();
    const gorunur = !panel.classList.contains('kapali') && kutu.width > 0;
    if (!gorunur) return { paddingTopLeft: [24, 24], paddingBottomRight: [24, 24] };
    if (window.innerWidth <= DAR_EKRAN) {
      return { paddingTopLeft: [16, 16], paddingBottomRight: [16, kapsayici.clientHeight - (kutu.top - kapsayici.getBoundingClientRect().top) + 12] };
    }
    return { paddingTopLeft: [kutu.right - kapsayici.getBoundingClientRect().left + 20, 24], paddingBottomRight: [56, 40] };
  }

  const api = {
    harita,
    riskGoster(url) {
      if (!url) { harita.removeLayer(risk); return; }
      risk.setUrl(url);
      if (!harita.hasLayer(risk)) risk.addTo(harita);
    },
    async riskSorgu(latlng) {
      if (!gorselSinir.contains(latlng)) return null;
      riskVerisi = riskVerisi || riskVerisiOku();
      const v = await riskVerisi;
      const z = 12;
      const kb = harita.project(gorselSinir.getNorthWest(), z), gd = harita.project(gorselSinir.getSouthEast(), z);
      const p = harita.project(latlng, z);
      const x = Math.floor((p.x - kb.x) / (gd.x - kb.x) * v.en), y = Math.floor((p.y - kb.y) / (gd.y - kb.y) * v.boy);
      if (x < 0 || y < 0 || x >= v.en || y >= v.boy) return null;
      const i = (y * v.en + x) * 4;
      if (v.piksel[i + 3] === 0) return null;
      return { sira: v.piksel[i], neden: v.piksel[i + 1], ege: v.piksel[i + 2] };
    },
    sigdir(sinir, enCokYakin = 15) {
      const kutu = L.latLngBounds(sinir), pay = dolgu();
      const hedef = Math.min(enCokYakin,
        harita.getBoundsZoom(kutu, false, L.point(pay.paddingTopLeft).add(pay.paddingBottomRight)));
      harita.fitBounds(kutu, { maxZoom: enCokYakin, ...pay, animate: Math.abs(hedef - harita.getZoom()) <= 1 });
    },
    ilGorunumu() { api.sigdir(ilSiniri, 11); },
  };
  api.ilGorunumu();
  return api;
}
