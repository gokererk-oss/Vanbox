// VanBox çevrimdışı Türkiye haritası. MapLibre GL + pmtiles + @protomaps/basemaps
// gömülüdür (/harita/kutuphane/); yazı tipleri ve simgeler de kutudadır.
// Veri: /harita/veri/turkiye.pmtiles (sudo ./harita-indir.sh), HTTP Range ile parça parça.
// Konum istenmez: tarayıcılar konumu yalnız https'te verir; bunun için Organic Maps.
// Durum <html data-harita="yukleniyor|hazir|yok|hata">, harita renk çeşidi data-harita-tema.
import * as maplibregl from '/harita/kutuphane/maplibre-gl.mjs';

const VERI = '/harita/veri/turkiye.pmtiles';
const TURKIYE = [[25.6, 35.8], [44.9, 42.2]];
const SINIR = [[5, 20], [65, 58]]; // dünyanın öbür ucuna kaymasın; dikey telefonda Türkiye sığsın
const ATIF = '© OpenStreetMap katkıda bulunanlar · Protomaps';
const TURKCE = {
  'NavigationControl.ZoomIn': 'Yakınlaştır',
  'NavigationControl.ZoomOut': 'Uzaklaştır',
  'NavigationControl.ResetBearing': 'Kuzeyi yukarı al',
  'AttributionControl.ToggleAttribution': 'Kaynakları göster',
  'AttributionControl.MapFeedback': 'Harita hakkında geri bildirim',
  'ScaleControl.Meters': 'm',
  'ScaleControl.Kilometers': 'km',
  'Popup.Close': 'Kapat',
  'CooperativeGesturesHandler.WindowsHelpText': 'Yakınlaştırmak için Ctrl + fare tekerleği',
  'CooperativeGesturesHandler.MacHelpText': 'Yakınlaştırmak için ⌘ + kaydırma',
  'CooperativeGesturesHandler.MobileHelpText': 'Haritayı iki parmakla kaydırın',
};

const kok = document.documentElement;
const sistem = window.matchMedia('(prefers-color-scheme: dark)');

function durum(d) { kok.setAttribute('data-harita', d); }

// VanBox teması (data-tema ya da sistem) → Protomaps renk çeşidi
function cesit() {
  const t = kok.getAttribute('data-tema') || (sistem.matches ? 'koyu' : 'acik');
  return t === 'koyu' ? 'dark' : 'light';
}

function tamAdres(yol) { return new URL(yol, window.location.href).href; }

function stil(c) {
  return {
    version: 8,
    glyphs: tamAdres('/harita/yazitipleri/') + '{fontstack}/{range}.pbf',
    sprite: tamAdres('/harita/simgeler/' + c),
    sources: {
      protomaps: { type: 'vector', url: 'pmtiles://' + tamAdres(VERI), attribution: ATIF },
    },
    layers: window.basemaps.layers('protomaps', window.basemaps.namedFlavor(c), { lang: 'tr' }),
  };
}

function mesaj(baslik, ayrinti) {
  document.getElementById('harita-mesaj-baslik').textContent = baslik;
  document.getElementById('harita-mesaj-ayrinti').textContent = ayrinti;
  document.getElementById('harita-mesaj').hidden = false;
}

async function veriVarMi() {
  try {
    return (await fetch(VERI, { method: 'HEAD', cache: 'no-store' })).ok;
  } catch (e) {
    return false;
  }
}

async function baslat() {
  durum('yukleniyor');
  if (!(await veriVarMi())) {
    mesaj('Harita henüz indirilmedi.', 'Kutuyu kuran kişi haritayı indirince burada görünür.');
    durum('yok');
    return;
  }
  const protokol = new window.pmtiles.Protocol();
  maplibregl.addProtocol('pmtiles', protokol.tile);

  let c = cesit();
  let harita;
  try {
    harita = new maplibregl.Map({
      container: 'harita',
      style: stil(c),
      bounds: TURKIYE,
      maxBounds: SINIR,
      maxZoom: 18,
      hash: true,            // adres #yakınlık/enlem/boylam: yenileyince yer korunur
      attributionControl: false,
      dragRotate: false,     // yanlışlıkla döndürme yok; kuzey hep yukarıda
      pitchWithRotate: false,
      touchPitch: false,
      locale: TURKCE,
    });
  } catch (e) {
    console.error(e);
    window.vanboxHaritaGosterilemiyor();
    return;
  }
  harita.touchZoomRotate.disableRotation();
  harita.keyboard.disableRotation();
  harita.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
  harita.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left');
  harita.addControl(new maplibregl.AttributionControl({ compact: false }), 'bottom-right');
  window.vanboxHarita = harita;

  let hicHazirOlmadi = true;
  let gosterilemez = false;
  function hazirOlunca() {
    harita.once('idle', () => {
      if (gosterilemez) return; // veri okunamadı: boş harita "hazır" sayılmaz
      hicHazirOlmadi = false;
      kok.setAttribute('data-harita-tema', c);
      document.getElementById('harita-mesaj').hidden = true; // geç gelen yedek mesajı kalksın
      durum('hazir');
    });
  }

  // Dinleyici varken MapLibre hatayı kendisi yazmaz; yine konsola yazılır.
  // Haritayı gösterilemez yapan tek hata: ilk açılışta veri kaynağının (pmtiles başlığı)
  // okunamaması. Tek bir karonun, yazı tipi parçasının ya da simgenin hatası sayılmaz.
  harita.on('error', (e) => {
    console.error(e.error || e);
    if (hicHazirOlmadi && e.sourceId === 'protomaps' && !e.tile) {
      gosterilemez = true;
      window.vanboxHaritaGosterilemiyor();
    }
  });
  hazirOlunca();

  function temaDegisti() {
    const yeni = cesit();
    if (yeni === c) return;
    c = yeni;
    durum('yukleniyor');
    harita.setStyle(stil(c));
    hazirOlunca();
  }
  new MutationObserver(temaDegisti).observe(kok, { attributes: true, attributeFilter: ['data-tema'] });
  if (sistem.addEventListener) sistem.addEventListener('change', temaDegisti);
}

baslat();
