// Çevrimdışı Türkiye haritası (/harita/) testleri. Veri: küçük gerçek çıkarım
// (tests/web/veri/kucuk.pmtiles, Kapadokya, z6–13). Sunucu HTTP Range destekler.
import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const burasi = path.dirname(fileURLToPath(import.meta.url));
const www = path.join(burasi, '..', '..', 'www');
const VERI = path.join(burasi, 'veri', 'kucuk.pmtiles');
const TIPLER = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript',
  '.mjs': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png',
  '.ico': 'image/x-icon', '.json': 'application/json', '.pbf': 'application/x-protobuf',
  '.webmanifest': 'application/manifest+json', '.pmtiles': 'application/vnd.pmtiles',
};
// Kapadokya: Göreme, Uçhisar, Ürgüp çevresi (fikstürün kutusu)
const KAPADOKYA = '#12.5/38.64/34.85';

let veriVar = true;
const aralikli = []; // [aralık başlığı, durum kodu]

function dosyaGonder(q, s, dosya, tip) {
  const boyut = fs.statSync(dosya).size;
  const aralik = q.headers.range;
  const m = aralik && /^bytes=(\d+)-(\d*)$/.exec(aralik);
  if (m) {
    const bas = Number(m[1]);
    const son = Math.min(m[2] ? Number(m[2]) : boyut - 1, boyut - 1);
    if (bas >= boyut || bas > son) {
      s.writeHead(416, { 'Content-Range': `bytes */${boyut}` });
      aralikli.push([aralik, 416]);
      return s.end();
    }
    s.writeHead(206, { 'Content-Type': tip, 'Accept-Ranges': 'bytes',
      'Content-Range': `bytes ${bas}-${son}/${boyut}`, 'Content-Length': son - bas + 1 });
    aralikli.push([aralik, 206]);
    if (q.method === 'HEAD') return s.end();
    return fs.createReadStream(dosya, { start: bas, end: son }).pipe(s);
  }
  s.writeHead(200, { 'Content-Type': tip, 'Accept-Ranges': 'bytes', 'Content-Length': boyut });
  if (q.method === 'HEAD') return s.end();
  fs.createReadStream(dosya).pipe(s);
}

const sunucu = http.createServer((q, s) => {
  const yol = decodeURIComponent(new URL(q.url, 'http://x').pathname);
  if (yol === '/harita/veri/turkiye.pmtiles') {
    if (!veriVar) { s.writeHead(404); return s.end(); }
    return dosyaGonder(q, s, VERI, TIPLER['.pmtiles']);
  }
  let dosya = path.join(www, yol);
  if (yol.endsWith('/')) dosya = path.join(dosya, 'index.html');
  if (!dosya.startsWith(www) || !fs.existsSync(dosya) || fs.statSync(dosya).isDirectory()) {
    s.writeHead(404); return s.end();
  }
  dosyaGonder(q, s, dosya, TIPLER[path.extname(dosya)] || 'application/octet-stream');
});

let tarayici, taban;
test.before(async () => {
  await new Promise(r => sunucu.listen(0, '127.0.0.1', r));
  taban = `http://127.0.0.1:${sunucu.address().port}`;
  // Başsız Chromium'da WebGL için yazılım çizici
  tarayici = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
});
test.after(async () => { await tarayici.close(); sunucu.close(); });

async function ac(adres = '/harita/' + KAPADOKYA,
  { vp = { width: 390, height: 844 }, renk = 'light', bekle = 'hazir', tema = null, once = null } = {}) {
  const baglam = await tarayici.newContext({ viewport: vp, colorScheme: renk });
  if (tema) await baglam.addInitScript(t => localStorage.setItem('vanbox:tema', t), tema);
  // Konum istenirse yakalansın
  await baglam.addInitScript(() => {
    window.__konumIstendi = 0;
    const g = navigator.geolocation;
    if (g) {
      g.getCurrentPosition = () => { window.__konumIstendi++; };
      g.watchPosition = () => { window.__konumIstendi++; return 0; };
    }
  });
  const sayfa = await baglam.newPage();
  sayfa.istekler = [];
  sayfa.yanitlar = [];
  sayfa.konsol = [];
  sayfa.on('request', r => sayfa.istekler.push(r.url()));
  sayfa.on('response', r => sayfa.yanitlar.push([r.url(), r.status()]));
  sayfa.on('console', m => { if (m.type() === 'error') sayfa.konsol.push(m.text()); });
  sayfa.on('pageerror', e => sayfa.konsol.push(String(e)));
  aralikli.length = 0;
  if (once) await once(sayfa);
  await sayfa.goto(taban + adres);
  if (bekle) await sayfa.waitForSelector(`html[data-harita="${bekle}"]`, { timeout: 30000 });
  sayfa.kapat = () => baglam.close();
  return sayfa;
}

const haritaTemasi = s => s.getAttribute('html', 'data-harita-tema');

test('harita yüklenir: canvas çizilir, veri Range ile gelir, dış istek ve konsol hatası yok', async () => {
  const s = await ac();
  const kutu = await s.locator('#harita canvas').boundingBox();
  assert.ok(kutu && kutu.width > 300 && kutu.height > 300, JSON.stringify(kutu));
  await s.waitForLoadState('networkidle');
  for (const u of s.istekler) assert.equal(new URL(u).hostname, '127.0.0.1', u);
  for (const [u, kod] of s.yanitlar) assert.ok(kod < 400, `${u} → ${kod}`);
  assert.deepEqual(s.konsol, []);
  // pmtiles parçaları HTTP Range ile alınır (nginx de 206 verir)
  assert.ok(aralikli.length >= 2, `aralık isteği: ${aralikli.length}`);
  for (const [, kod] of aralikli) assert.equal(kod, 206);
  const yollar = s.istekler.map(u => decodeURIComponent(new URL(u).pathname));
  assert.ok(yollar.includes('/harita/veri/turkiye.pmtiles'));
  assert.ok(yollar.some(y => y.startsWith('/harita/yazitipleri/Noto Sans ') && y.endsWith('.pbf')), 'yazı tipi isteği yok');
  assert.ok(yollar.some(y => /^\/harita\/simgeler\/light(@2x)?\.png$/.test(y)), 'simge isteği yok');
  await s.kapat();
});

test('etiketler Türkçe ve Türkçe harfler çizilir', async () => {
  const s = await ac();
  const adlar = await s.evaluate(() => window.vanboxHarita.queryRenderedFeatures()
    .filter(f => f.layer.type === 'symbol')
    .map(f => f.properties['name:tr'] || f.properties.name).filter(Boolean));
  assert.ok(adlar.length > 3, adlar.join(', '));
  assert.ok(adlar.some(a => /[çğıöşüÇĞİÖŞÜ]/.test(a)), adlar.join(', '));
  // Gerekli bütün yazı tipi aralıkları gömülü (eksik glif isteği 404 vermez)
  for (const [u, kod] of s.yanitlar) if (u.includes('/yazitipleri/')) assert.equal(kod, 200, u);
  await s.kapat();
});

test('atıf Türkçe ve görünür; konum düğmesi yok, konum istenmez', async () => {
  const s = await ac();
  const atif = s.locator('.maplibregl-ctrl-attrib');
  assert.ok(await atif.isVisible());
  assert.match(await atif.innerText(), /© OpenStreetMap katkıda bulunanlar · Protomaps/);
  assert.equal(await s.locator('.maplibregl-ctrl-geolocate').count(), 0);
  assert.ok(await s.getByText('Konum için telefonda Organic Maps kullanın').isVisible());
  assert.equal(await s.evaluate(() => window.__konumIstendi), 0);
  const kaynak = fs.readFileSync(path.join(www, 'harita', 'harita.js'), 'utf8');
  assert.doesNotMatch(kaynak, /geolocation|GeolocateControl/);
  await s.kapat();
});

test('başlık: VanBox, ← Ana sayfa, tema düğmesi', async () => {
  const s = await ac();
  assert.equal(await s.title(), 'Harita · VanBox');
  assert.equal(await s.getByRole('link', { name: '← Ana sayfa' }).getAttribute('href'), '/');
  assert.ok(await s.locator('header img[alt="VanBox"]:visible').count() === 1);
  assert.ok(await s.locator('#tema-dugmesi').isVisible());
  await s.kapat();
});

test('yakınlaştırma düğmeleri ve ölçek', async () => {
  const s = await ac();
  const once = await s.evaluate(() => window.vanboxHarita.getZoom());
  await s.getByRole('button', { name: 'Yakınlaştır' }).click();
  // canlandırma bitsin: yarıda Uzaklaştır'a basılırsa başka bir yakınlıkta durur
  await s.waitForFunction(z => window.vanboxHarita.getZoom() > z + 0.99 && !window.vanboxHarita.isMoving(), once);
  await s.getByRole('button', { name: 'Uzaklaştır' }).click();
  await s.waitForFunction(z => Math.abs(window.vanboxHarita.getZoom() - z) < 0.01, once);
  assert.match(await s.locator('.maplibregl-ctrl-scale').innerText(), /^\d+\s(m|km)$/); // MapLibre: bölünmez boşluk
  await s.kapat();
});

test('başlangıç görünümü Türkiye', async () => {
  const s = await ac('/harita/');
  const [b, d] = await s.evaluate(() => {
    const k = window.vanboxHarita.getBounds();
    return [[k.getWest(), k.getSouth()], [k.getEast(), k.getNorth()]];
  });
  // Türkiye kutusu (25.6–44.9 D, 35.8–42.2 K) görünür alanın içinde
  assert.ok(b[0] <= 26 && b[1] <= 36 && d[0] >= 44.5 && d[1] >= 42, JSON.stringify([b, d]));
  assert.deepEqual(s.konsol, []);
  await s.kapat();
});

test('tema: harita sistem temasını ve VanBox düğmesini izler', async () => {
  const s = await ac(undefined, { renk: 'dark' });
  assert.equal(await haritaTemasi(s), 'dark');
  await s.locator('#tema-dugmesi').click();
  await s.waitForSelector('html[data-harita-tema="light"][data-harita="hazir"]');
  assert.equal(await s.evaluate(() => localStorage.getItem('vanbox:tema')), 'acik');
  await s.locator('#tema-dugmesi').click();
  await s.waitForSelector('html[data-harita-tema="dark"][data-harita="hazir"]');
  const yollar = s.istekler.map(u => new URL(u).pathname);
  assert.ok(yollar.some(y => /^\/harita\/simgeler\/dark(@2x)?\.png$/.test(y)));
  assert.ok(yollar.some(y => /^\/harita\/simgeler\/light(@2x)?\.png$/.test(y)));
  assert.deepEqual(s.konsol, []);
  await s.kapat();

  const s2 = await ac(undefined, { renk: 'dark', tema: 'acik' });
  assert.equal(await haritaTemasi(s2), 'light');
  await s2.kapat();
});

test('veri yoksa "Harita henüz indirilmedi"', async () => {
  veriVar = false;
  try {
    const s = await ac(undefined, { bekle: 'yok' });
    const mesaj = s.locator('#harita-mesaj');
    assert.ok(await mesaj.isVisible());
    assert.match(await mesaj.innerText(), /Harita henüz indirilmedi/);
    assert.equal(await s.locator('#harita canvas').count(), 0);
    assert.equal(await s.getByRole('link', { name: '← Ana sayfa' }).getAttribute('href'), '/');
    for (const u of s.istekler) assert.equal(new URL(u).hostname, '127.0.0.1', u);
    await s.kapat();
  } finally {
    veriVar = true;
  }
});

for (const [ad, vp] of [['mobil', { width: 390, height: 844 }], ['masaüstü', { width: 1440, height: 900 }]]) {
  test(`${ad}: yatay taşma yok, dokunma hedefleri ≥ 44 px, harita ekranı doldurur`, async () => {
    const s = await ac(undefined, { vp });
    assert.ok(await s.evaluate(() => document.documentElement.scrollWidth) <= vp.width, 'yatay taşma');
    assert.ok(await s.evaluate(() => document.documentElement.scrollHeight) <= vp.height, 'dikey kaydırma');
    for (const a of await s.locator('a, button').all()) {
      if (!(await a.isVisible())) continue;
      const k = await a.boundingBox();
      const ad2 = (await a.getAttribute('aria-label')) || (await a.innerText());
      assert.ok(k.height >= 44 && k.width >= 44, `${ad2} ${k.width}×${k.height}`);
    }
    const harita = await s.locator('#harita').boundingBox();
    assert.ok(harita.height >= vp.height * 0.6, `harita yüksekliği ${harita.height}`);
    await s.kapat();
  });
}

test('tema ilk boyamadan önce uygulanır; dış kaynak yok', () => {
  const html = fs.readFileSync(path.join(www, 'harita', 'index.html'), 'utf8');
  const bas = html.slice(0, html.indexOf('</head>'));
  const betik = bas.indexOf('vanbox:tema');
  assert.ok(betik > 0 && betik < bas.indexOf('rel="stylesheet"'));
  assert.doesNotMatch(html, /https?:\/\//);
  const js = fs.readFileSync(path.join(www, 'harita', 'harita.js'), 'utf8');
  assert.doesNotMatch(js, /https?:\/\//);
});

test('gömülü kütüphaneler sabit sürümde ve lisanslı', () => {
  const k = path.join(www, 'harita', 'kutuphane');
  const benioku = fs.readFileSync(path.join(k, 'README.md'), 'utf8');
  for (const s of ['maplibre-gl 6.22.0', 'pmtiles 4.5.0', '@protomaps/basemaps 5.7.2']) {
    assert.ok(benioku.includes(s), s);
  }
  for (const f of ['maplibre-gl.mjs', 'maplibre-gl-worker.mjs', 'maplibre-gl.css', 'pmtiles.js',
    'basemaps.js', 'LICENSE-maplibre-gl.txt', 'LICENSE-pmtiles.txt', 'LICENSE-basemaps.md',
    'LICENSE-fflate.txt']) {
    assert.ok(fs.existsSync(path.join(k, f)), f);
  }
  assert.ok(fs.existsSync(path.join(www, 'harita', 'yazitipleri', 'OFL.txt')));
  assert.ok(fs.existsSync(path.join(www, 'harita', 'simgeler', 'LICENSE.md')));
});

const GOSTEREMIYOR = /Bu tarayıcı haritayı gösteremiyor/;

test('kütüphane yüklenemezse (eski tarayıcı) 20 sn sonra düz mesaj', async () => {
  const s = await ac(undefined, {
    bekle: null,
    once: async p => {
      await p.clock.install();
      await p.route('**/maplibre-gl.mjs', r => r.abort());
    },
  });
  await s.waitForLoadState('load');
  assert.ok(!(await s.locator('#harita-mesaj').isVisible()));
  await s.clock.fastForward(21000);
  await s.waitForSelector('html[data-harita="hata"]');
  assert.ok(await s.locator('#harita-mesaj').isVisible());
  assert.match(await s.locator('#harita-mesaj').innerText(), GOSTEREMIYOR);
  await s.kapat();
});

test('nomodule yedeği: modül desteklemeyen tarayıcı mesajı görür', () => {
  const html = fs.readFileSync(path.join(www, 'harita', 'index.html'), 'utf8');
  assert.match(html, /<script nomodule>window\.vanboxHaritaGosterilemiyor\(\);<\/script>/);
});

test('harita dosyası okunamazsa (bozuk) mesaj', async () => {
  const s = await ac(undefined, {
    bekle: 'hata',
    once: p => p.route('**/harita/veri/turkiye.pmtiles', r => (r.request().method() === 'HEAD'
      ? r.continue()
      : r.fulfill({ status: 200, contentType: 'application/vnd.pmtiles', body: 'bozuk veri' }))),
  });
  assert.ok(await s.locator('#harita-mesaj').isVisible());
  assert.match(await s.locator('#harita-mesaj').innerText(), GOSTEREMIYOR);
  await s.kapat();
});

test('tek karo hatası ve geç kalan zamanlayıcı hazır haritayı bozmaz', async () => {
  const s = await ac(undefined, { once: async p => { await p.clock.install(); await p.clock.resume(); } });
  await s.evaluate(() => window.vanboxHarita.fire('error',
    { error: new Error('tek karo'), tile: {}, sourceId: 'protomaps' }));
  await s.clock.fastForward(21000);
  await s.waitForTimeout(200);
  assert.equal(await s.getAttribute('html', 'data-harita'), 'hazir');
  assert.ok(!(await s.locator('#harita-mesaj').isVisible()));
  // hata yutulmaz, konsola yazılır
  assert.ok(s.konsol.some(m => m.includes('tek karo')), s.konsol.join('\n'));
  await s.kapat();
});
