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
const TIPLER = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon',
  '.webmanifest': 'application/manifest+json',
};
let fikstur = null; // dosya adı ya da null (404)
let gecikme = 0;    // /durum.json yanıtı için bekleme (ms)

const sunucu = http.createServer((q, s) => {
  const yol = new URL(q.url, 'http://x').pathname;
  if (yol === '/durum.json') {
    const yanitla = () => {
      if (!fikstur) { s.writeHead(404); return s.end(); }
      s.writeHead(200, { 'Content-Type': 'application/json' });
      return s.end(fs.readFileSync(path.join(burasi, fikstur)));
    };
    return gecikme ? setTimeout(yanitla, gecikme) : yanitla();
  }
  const dosya = path.join(www, yol === '/' ? 'index.html' : yol);
  if (!dosya.startsWith(www) || !fs.existsSync(dosya) || fs.statSync(dosya).isDirectory()) {
    s.writeHead(404); return s.end();
  }
  s.writeHead(200, { 'Content-Type': TIPLER[path.extname(dosya)] || 'application/octet-stream' });
  s.end(fs.readFileSync(dosya));
});

let tarayici, taban;
test.before(async () => {
  await new Promise(r => sunucu.listen(0, '127.0.0.1', r));
  taban = `http://127.0.0.1:${sunucu.address().port}`;
  tarayici = await chromium.launch();
});
test.after(async () => { await tarayici.close(); sunucu.close(); });

async function ac(f, { vp = { width: 390, height: 844 }, istekler, renk = 'light', bekle = true } = {}) {
  fikstur = f;
  const baglam = await tarayici.newContext({ viewport: vp, colorScheme: renk });
  const sayfa = await baglam.newPage();
  sayfa.yanitlar = [];
  sayfa.on('response', r => sayfa.yanitlar.push([r.url(), r.status()]));
  if (istekler) sayfa.on('request', r => istekler.push(r.url()));
  await sayfa.goto(taban + '/');
  if (bekle) {
    if (f) await sayfa.waitForSelector('#durum-degerler:not([hidden])');
    else await sayfa.waitForSelector('#durum-hata:not([hidden])');
  }
  sayfa.kapat = () => baglam.close();
  return sayfa;
}

// Görünür bilgi kartları: [ad, href, metin]
async function bilgiKartlari(s) {
  return s.locator('#kitaplar a.karo').evaluateAll(l => l
    .filter(a => !a.hidden && a.offsetParent !== null)
    .map(a => [a.dataset.kart || '', a.getAttribute('href'), a.innerText.replace(/\s+/g, ' ').trim()]));
}

const arkaPlan = s => s.evaluate(() => getComputedStyle(document.body).backgroundColor);
const ACIK_ZEMIN = 'rgb(247, 245, 241)';  // tokens: light background #F7F5F1
const KOYU_ZEMIN = 'rgb(16, 20, 24)';     // tokens: dark background #101418

test('başlık: VanBox logosu ve slogan', async () => {
  const s = await ac('durum-vanbox.json');
  assert.equal(await s.title(), 'VanBox');
  assert.equal(await s.getByRole('heading', { level: 1 }).count(), 1);
  assert.equal(await s.getByRole('heading', { level: 1, name: 'VanBox', exact: true }).count(), 1);
  const logo = s.locator('h1 img:visible');
  assert.equal(await logo.count(), 1);
  assert.equal(await logo.getAttribute('src'), '/marka/logo-horizontal.svg');
  assert.ok(await logo.evaluate(i => i.complete && i.naturalWidth > 0), 'logo yüklenmedi');
  assert.ok(await s.getByText('Yolculukta bilgi ve eğlence hep yanında.').isVisible());
  await s.kapat();
});

test('bölüm sırası: uyarı, filmler, rehberler, bilgi, oyunlar, durum, Wi-Fi', async () => {
  const s = await ac('durum-uyarili.json');
  const sira = await s.evaluate(() => {
    const el = [
      document.getElementById('uyarilar'),
      document.getElementById('film-dugmesi'),
      document.getElementById('rehber-dugmesi'),
      ...[...document.querySelectorAll('h2')],
      document.getElementById('wifi-adi'),
    ];
    for (let i = 1; i < el.length; i++) {
      if (!(el[i - 1].compareDocumentPosition(el[i]) & Node.DOCUMENT_POSITION_FOLLOWING)) return `sıra bozuk: ${i}`;
    }
    return [...document.querySelectorAll('h2')].map(h => h.textContent.trim());
  });
  assert.deepEqual(sira, ['Bilgi', 'Oyunlar', 'Kutu Durumu']);
  await s.kapat();
});

test('filmler ve rehberler Jellyfin\'e gider', async () => {
  const s = await ac('durum-vanbox.json');
  const film = s.locator('#film-dugmesi');
  assert.equal(await film.getAttribute('href'), '/jellyfin/');
  assert.match(await film.innerText(), /Filmler ve Diziler/);
  const rehber = s.locator('#rehber-dugmesi');
  assert.equal(await rehber.getAttribute('href'), '/jellyfin/');
  assert.match(await rehber.innerText(), /Rehberler/);
  await s.kapat();
});

test('hızlı bilgi kartları yüklü kitaplara göre', async () => {
  let s = await ac('durum-vanbox.json');
  assert.deepEqual(await bilgiKartlari(s), [
    ['vikipedi', '/wiki/content/wikipedia_tr_all_maxi_2026-10', 'Vikipedi – Türkçe'],
    ['ifixit', '/wiki/content/ifixit_tr_all_2026-09', 'iFixit – Türkçe'],
    ['afet', '/wiki/content/zimgit-post-disaster_en_2024-05', 'Afet Rehberi İngilizce'],
    ['ilk-yardim', '/wiki/content/mdwiki_en_all_maxi_2026-10', 'İlk Yardım İngilizce'],
    ['harita', '/harita/', 'Harita – Türkiye'],
    ['', '/wiki/', 'Tüm arşivler'],
  ]);
  await s.kapat();

  // Yalnız Türkçe Vikipedi yüklüyse diğer hızlı kartlar gizli
  s = await ac('durum-ornek.json');
  assert.deepEqual(await bilgiKartlari(s), [
    ['vikipedi', '/wiki/content/wikipedia_tr_all_maxi_2026-10', 'Vikipedi – Türkçe'],
    ['', '/wiki/', 'Tüm arşivler'],
  ]);
  await s.kapat();
});

test('hızlı bilgi kartları: öncelik sırası ve yedek kitaplar', async () => {
  const kitap = (ad, dil) => ({ ad, baslik: ad, dil, url: '/wiki/content/' + ad });
  const d = JSON.parse(fs.readFileSync(path.join(burasi, 'durum-ornek.json'), 'utf8'));
  d.kitaplar = [
    kitap('mdwiki_en_all_maxi_2026-10', 'eng'),
    kitap('ready.gov_en_all_2026-08', 'eng'),
    kitap('wikipedia_en_medicine_maxi_2026-10', 'eng'),
    kitap('ifixit_en_all_2026-09', 'eng'),
  ];
  fs.writeFileSync(path.join(burasi, '.gecici-r22.json'), JSON.stringify(d));
  try {
    const s = await ac('.gecici-r22.json');
    assert.deepEqual(await bilgiKartlari(s), [
      ['afet', '/wiki/content/ready.gov_en_all_2026-08', 'Afet Rehberi İngilizce'],
      ['ilk-yardim', '/wiki/content/wikipedia_en_medicine_maxi_2026-10', 'İlk Yardım İngilizce'],
      ['', '/wiki/', 'Tüm arşivler'],
    ]);
    await s.kapat();
  } finally {
    fs.unlinkSync(path.join(burasi, '.gecici-r22.json'));
  }
});

test('durum gelmeden ve gelmezse yalnız "Tüm arşivler"', async () => {
  gecikme = 1500;
  try {
    const s = await ac('durum-vanbox.json', { bekle: false });
    await s.waitForSelector('#tum-arsivler');
    assert.deepEqual(await bilgiKartlari(s), [['', '/wiki/', 'Tüm arşivler']]);
    await s.kapat();
  } finally {
    gecikme = 0;
  }
  const s = await ac(null);
  assert.deepEqual(await bilgiKartlari(s), [['', '/wiki/', 'Tüm arşivler']]);
  await s.kapat();
});

test('Harita kartı yalnız harita indirildiyse', async () => {
  let s = await ac('durum-vanbox.json');
  const kart = s.locator('#kitaplar [data-kart="harita"]');
  assert.ok(await kart.isVisible());
  assert.equal(await kart.getAttribute('href'), '/harita/');
  assert.equal(await kart.locator('use').first().getAttribute('href'), '#i-map');
  const simge = await kart.locator('svg').first().boundingBox();
  assert.ok(simge.width >= 22 && simge.width <= 30, `simge ${simge.width}`);
  await s.kapat();
  // harita alanı yok / var değil / durum alınamadı → gizli
  s = await ac('durum-ornek.json');
  assert.ok(!(await s.locator('#kitaplar [data-kart="harita"]').isVisible()));
  await s.kapat();
  const d = JSON.parse(fs.readFileSync(path.join(burasi, 'durum-vanbox.json'), 'utf8'));
  d.harita = { var: false, tarih: null };
  fs.writeFileSync(path.join(burasi, '.gecici-harita.json'), JSON.stringify(d));
  try {
    s = await ac('.gecici-harita.json');
    assert.ok(!(await s.locator('#kitaplar [data-kart="harita"]').isVisible()));
    await s.kapat();
  } finally {
    fs.unlinkSync(path.join(burasi, '.gecici-harita.json'));
  }
  s = await ac(null);
  assert.ok(!(await s.locator('#kitaplar [data-kart="harita"]').isVisible()));
  await s.kapat();
});

// Bilgi kartlarının satırları: her satır için [kart sayısı, doluluk (0–1)]
async function bilgiSatirlari(s) {
  return s.evaluate(() => {
    const kap = document.getElementById('kitaplar').getBoundingClientRect();
    const satir = new Map();
    for (const a of document.querySelectorAll('#kitaplar a.karo')) {
      if (a.hidden || a.offsetParent === null) continue;
      const k = a.getBoundingClientRect();
      const y = Math.round(k.top);
      const o = satir.get(y) || { n: 0, sol: Infinity, sag: -Infinity };
      o.n++; o.sol = Math.min(o.sol, k.left); o.sag = Math.max(o.sag, k.right);
      satir.set(y, o);
    }
    return [...satir.values()].map(o => [o.n, Math.round((o.sag - o.sol) / kap.width * 100) / 100]);
  });
}

test('Bilgi kartları: mobilde boş hücre yok, masaüstünde tek satır (haritalı ve haritasız)', async () => {
  const d = JSON.parse(fs.readFileSync(path.join(burasi, 'durum-vanbox.json'), 'utf8'));
  delete d.harita;
  fs.writeFileSync(path.join(burasi, '.gecici-haritasiz.json'), JSON.stringify(d));
  try {
    for (const f of ['durum-vanbox.json', '.gecici-haritasiz.json', 'durum-ornek.json']) {
      let s = await ac(f);
      const mobil = await bilgiSatirlari(s);
      for (const [n, dolu] of mobil) assert.ok(dolu > 0.99 && n <= 2, `${f} mobil ${JSON.stringify(mobil)}`);
      await s.kapat();
      s = await ac(f, { vp: { width: 1440, height: 900 } });
      const masa = await bilgiSatirlari(s);
      assert.equal(masa.length, 1, `${f} masaüstü ${JSON.stringify(masa)}`);
      await s.kapat();
    }
  } finally {
    fs.unlinkSync(path.join(burasi, '.gecici-haritasiz.json'));
  }
});

test('oyunlar doğrudan oyun sayfalarına', async () => {
  const s = await ac('durum-vanbox.json');
  const oyunlar = await s.locator('#oyunlar a').evaluateAll(l => l.map(a => [a.innerText.trim(), a.getAttribute('href')]));
  assert.deepEqual(oyunlar, [
    ['Sudoku', '/oyunlar/sudoku.html'],
    ['Üçle Patlat', '/oyunlar/uclu.html'],
    ['Hafıza Kartları', '/oyunlar/hafiza.html'],
    ['Adam Asmaca', '/oyunlar/adam-asmaca.html'],
  ]);
  await s.kapat();
});

test('uyarılar yalnız gerçek uyarı varsa', async () => {
  let s = await ac('durum-uyarili.json');
  assert.ok(await s.locator('#uyarilar').isVisible());
  assert.match(await s.locator('#uyarilar').innerText(), /Disk dolmak üzere \(%93 dolu\)\./);
  await s.kapat();
  s = await ac('durum-ornek.json');
  assert.ok(!(await s.locator('#uyarilar').isVisible()));
  await s.kapat();
  s = await ac(null);
  assert.ok(!(await s.locator('#uyarilar').isVisible()));
  await s.kapat();
});

const deger = (s, id) => s.locator(`#${id}`).innerText().then(t => t.replace(/\s+/g, ' ').trim());

test('durum değerleri gerçek veriden', async () => {
  let s = await ac('durum-vanbox.json');
  assert.equal(await deger(s, 'durum-disk'), '620 GB boş Depolama');
  assert.equal(await deger(s, 'durum-sicaklik'), '48 °C Sıcaklık');
  assert.match(await deger(s, 'durum-video'), /^2 video hazırlanıyor /);
  assert.match(await deger(s, 'durum-guncelleme'), /^\d\d:\d\d Güncellendi$/);
  await s.kapat();
  s = await ac('durum-ornek.json');
  assert.match(await deger(s, 'durum-disk'), /^1,2 TB boş/);
  assert.match(await deger(s, 'durum-sicaklik'), /^47,5 °C/);
  assert.doesNotMatch(await s.locator('#durum-kutusu').innerText(), /voltaj/i);
  await s.kapat();
});

test('eksik durum alanları "bilinmiyor"', async () => {
  let s = await ac('durum-bilinmiyor.json');
  assert.equal(await deger(s, 'durum-disk'), 'bilinmiyor Depolama');
  assert.equal(await deger(s, 'durum-sicaklik'), 'bilinmiyor Sıcaklık');
  assert.match(await deger(s, 'durum-video'), /^bilinmiyor /);
  assert.equal(await deger(s, 'durum-guncelleme'), 'bilinmiyor Güncellendi');
  await s.kapat();
  s = await ac('durum-disk-yok.json');
  assert.equal(await deger(s, 'durum-disk'), 'Disk bulunamadı Depolama');
  assert.equal(await deger(s, 'durum-sicaklik'), '51,3 °C Sıcaklık');
  assert.match(await deger(s, 'durum-video'), /^Hazırlanan video yok /);
  await s.kapat();
});

test('video kuyruğu ve düşük voltaj', async () => {
  const s = await ac('durum-ornek.json');
  const metin = await s.locator('#durum-kutusu').innerText();
  assert.match(metin, /2 video hazırlanıyor/);
  assert.match(metin, /Friends S01E01\.mkv/);
  await s.kapat();
  const d = JSON.parse(fs.readFileSync(path.join(burasi, 'durum-ornek.json'), 'utf8'));
  d.video.duraklatildi_voltaj = true;
  fs.writeFileSync(path.join(burasi, '.gecici-voltaj.json'), JSON.stringify(d));
  try {
    const s2 = await ac('.gecici-voltaj.json');
    assert.match(await s2.locator('#durum-video').innerText(), /Video hazırlama bekliyor \(düşük voltaj\)/);
    await s2.kapat();
  } finally {
    fs.unlinkSync(path.join(burasi, '.gecici-voltaj.json'));
  }
});

test('durum alınamazsa', async () => {
  const s = await ac(null);
  assert.match(await s.locator('#durum-hata').innerText(), /Durum bilgisi alınamadı/);
  assert.ok(!(await s.locator('#durum-degerler').isVisible()));
  assert.equal(await s.locator('#film-dugmesi').getAttribute('href'), '/jellyfin/');
  assert.equal(await s.getByRole('link', { name: /Tüm arşivler/ }).getAttribute('href'), '/wiki/');
  await s.kapat();
});

test('Wi-Fi adı ve adres alt bilgide', async () => {
  const s = await ac('durum-ornek.json');
  assert.equal(await s.locator('#wifi-adi').innerText(), 'AileKutusu'); // durum.json'dan
  assert.equal(await s.getByRole('link', { name: 'http://kutu.lan' }).getAttribute('href'), 'http://kutu.lan');
  const alt = (await s.locator('footer').textContent()).replace(/\s+/g, ' ');
  assert.match(alt, /http:\/\/kutu\.lan · http:\/\/10\.42\.0\.1/);
  assert.ok(await s.getByText('· http://10.42.0.1').isVisible());
  await s.kapat();
  const s2 = await ac(null);
  assert.equal(await s2.locator('#wifi-adi').innerText(), 'VanBox');
  await s2.kapat();
});

test('tema: sistem varsayılanı, düğmeyle değişir ve kalıcıdır', async () => {
  const s = await ac('durum-vanbox.json', { renk: 'dark' });
  assert.equal(await s.getAttribute('html', 'data-tema'), null);
  assert.equal(await arkaPlan(s), KOYU_ZEMIN);
  const dugme = s.locator('#tema-dugmesi');
  assert.equal(await dugme.getAttribute('aria-label'), 'Açık tema');
  const k = await dugme.boundingBox();
  assert.ok(k.width >= 44 && k.height >= 44, `${k.width}×${k.height}`);
  assert.ok(await s.locator('h1 img[src="/marka/logo-white.svg"]').isVisible());

  await dugme.click();
  assert.equal(await s.getAttribute('html', 'data-tema'), 'acik');
  assert.equal(await arkaPlan(s), ACIK_ZEMIN);
  assert.equal(await dugme.getAttribute('aria-label'), 'Koyu tema');
  assert.equal(await s.evaluate(() => localStorage.getItem('vanbox:tema')), 'acik');
  assert.ok(await s.locator('h1 img[src="/marka/logo-horizontal.svg"]').isVisible());

  await s.reload();
  assert.equal(await s.getAttribute('html', 'data-tema'), 'acik');
  assert.equal(await arkaPlan(s), ACIK_ZEMIN);
  await s.getByRole('button', { name: 'Koyu tema' }).click();
  assert.equal(await s.getAttribute('html', 'data-tema'), 'koyu');
  assert.equal(await arkaPlan(s), KOYU_ZEMIN);
  assert.equal(await s.evaluate(() => localStorage.getItem('vanbox:tema')), 'koyu');
  await s.kapat();
});

test('tema ilk boyamadan önce uygulanır', () => {
  const html = fs.readFileSync(path.join(www, 'index.html'), 'utf8');
  const bas = html.slice(0, html.indexOf('</head>'));
  const betik = bas.indexOf('vanbox:tema');
  assert.ok(betik > 0, 'head içinde tema betiği yok');
  assert.ok(betik < bas.indexOf('rel="stylesheet"'), 'tema betiği stillerden sonra');
  assert.doesNotMatch(bas, /<script[^>]+src=/, 'head içinde dış betik var');
});

for (const [ad, vp] of [['mobil', { width: 390, height: 844 }], ['masaüstü', { width: 1440, height: 900 }]]) {
  for (const renk of ['light', 'dark']) {
    test(`${ad} ${renk}: yatay taşma yok, dokunma hedefleri ≥ 44 px`, async () => {
      const s = await ac('durum-uyarili.json', { vp, renk });
      assert.ok(await s.evaluate(() => document.documentElement.scrollWidth) <= vp.width, 'yatay taşma');
      for (const a of await s.locator('a, button').all()) {
        if (!(await a.isVisible())) continue;
        const kutu = await a.boundingBox();
        const ad2 = (await a.getAttribute('aria-label')) || (await a.innerText());
        assert.ok(kutu.height >= 44 && kutu.width >= 44, `${ad2} ${kutu.width}×${kutu.height}`);
      }
      await s.kapat();
    });
  }
}

test('dış kaynak yok, eksik dosya yok', async () => {
  const istekler = [];
  const s = await ac('durum-uyarili.json', { istekler });
  await s.waitForLoadState('networkidle');
  assert.ok(istekler.length > 0);
  for (const u of istekler) assert.equal(new URL(u).hostname, '127.0.0.1', u);
  for (const [u, kod] of s.yanitlar) assert.ok(kod < 400, `${u} → ${kod}`);
  await s.kapat();
});

function pngBoyutu(tampon) {
  assert.equal(tampon.subarray(1, 4).toString('latin1'), 'PNG');
  return `${tampon.readUInt32BE(16)}x${tampon.readUInt32BE(20)}`;
}

test('favicon, apple-touch-icon ve manifest geçerli dosyalara gider', async () => {
  const s = await ac('durum-vanbox.json');
  const baglantilar = await s.locator('link[rel~="icon"], link[rel="apple-touch-icon"], link[rel="manifest"]')
    .evaluateAll(l => l.map(e => [e.rel, e.getAttribute('href'), e.getAttribute('sizes')]));
  const reller = baglantilar.map(b => b[0]);
  assert.ok(reller.includes('icon') && reller.includes('apple-touch-icon') && reller.includes('manifest'), reller.join());
  for (const [rel, href, boyut] of baglantilar) {
    assert.match(href, rel === 'manifest' ? /^\/manifest\.webmanifest$/ : /^\/marka\//);
    const y = await s.request.get(taban + href);
    assert.equal(y.status(), 200, href);
    if (href.endsWith('.png') && boyut) assert.equal(pngBoyutu(await y.body()), boyut, href);
  }
  const manifest = await (await s.request.get(taban + '/manifest.webmanifest')).json();
  assert.equal(manifest.name, 'VanBox');
  assert.equal(manifest.start_url, '/');
  assert.equal(manifest.lang, 'tr');
  assert.equal(manifest.display, 'minimal-ui'); // /wiki/ sayfalarından geri dönülebilsin
  assert.ok(manifest.icons.length >= 3);
  for (const ikon of manifest.icons) {
    assert.match(ikon.src, /^\/marka\//);
    const y = await s.request.get(taban + ikon.src);
    assert.equal(y.status(), 200, ikon.src);
    assert.equal(pngBoyutu(await y.body()), ikon.sizes, ikon.src);
  }
  assert.ok(manifest.icons.some(i => i.purpose === 'maskable'));
  assert.equal(await s.evaluate(async () => (await navigator.serviceWorker.getRegistrations()).length), 0);
  await s.kapat();
});

test('dosya adı HTML olarak yorumlanmaz', async () => {
  const d = JSON.parse(fs.readFileSync(path.join(burasi, 'durum-ornek.json'), 'utf8'));
  d.video.isleniyor = '<img src=x onerror="window.pwn=1">.mkv';
  d.kitaplar[0].ad = 'wikipedia_tr_all_<b>x</b>';
  d.uyarilar = ['<img src=y onerror="window.pwn=2">'];
  fs.writeFileSync(path.join(burasi, '.gecici.json'), JSON.stringify(d));
  try {
    const s = await ac('.gecici.json');
    assert.equal(await s.evaluate(() => window.pwn), undefined);
    assert.match(await s.locator('#durum-kutusu').innerText(), /<img src=x/);
    assert.match(await s.locator('#uyarilar').innerText(), /<img src=y/);
    await s.kapat();
  } finally {
    fs.unlinkSync(path.join(burasi, '.gecici.json'));
  }
});

test('uzun süren video işaretlenir', async () => {
  const d = JSON.parse(fs.readFileSync(path.join(burasi, 'durum-ornek.json'), 'utf8'));
  d.video.uzun_suren = true;
  fs.writeFileSync(path.join(burasi, '.gecici-uzun.json'), JSON.stringify(d));
  try {
    const s = await ac('.gecici-uzun.json');
    assert.match(await s.locator('#durum-video').innerText(), /2 video hazırlanıyor \(uzun sürebilir\)/);
    await s.kapat();
  } finally {
    fs.unlinkSync(path.join(burasi, '.gecici-uzun.json'));
  }
});
