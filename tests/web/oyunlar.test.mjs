import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { takasGecerliMi } from '../../www/oyunlar/uclu-mantik.js';
import { TASLAR } from '../../www/oyunlar/uclu-taslar.js';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const burasi = path.dirname(fileURLToPath(import.meta.url));
const www = path.join(burasi, '..', '..', 'www');
const TIPLER = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon',
  '.webmanifest': 'application/manifest+json',
};

// nginx gibi: klasör isteğinde index.html; /durum.json yok (404)
const sunucu = http.createServer((q, s) => {
  let yol = decodeURIComponent(new URL(q.url, 'http://x').pathname);
  if (yol.endsWith('/')) yol += 'index.html';
  const dosya = path.join(www, yol);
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

const SAYFALAR = {
  oyunlar: '/oyunlar/',
  sudoku: '/oyunlar/sudoku.html',
  uclu: '/oyunlar/uclu.html',
  hafiza: '/oyunlar/hafiza.html',
  'adam-asmaca': '/oyunlar/adam-asmaca.html',
};

async function ac(yol, secenek = {}) {
  const baglam = await tarayici.newContext({ viewport: { width: 390, height: 844 }, ...secenek });
  const sayfa = await baglam.newPage();
  sayfa.hatalar = [];
  sayfa.istekler = [];
  sayfa.on('console', m => { if (m.type() === 'error') sayfa.hatalar.push(m.text()); });
  sayfa.on('pageerror', e => sayfa.hatalar.push(String(e)));
  sayfa.on('request', r => sayfa.istekler.push(r.url()));
  sayfa.yanitlar = [];
  sayfa.on('response', r => sayfa.yanitlar.push([r.url(), r.status()]));
  await sayfa.goto(taban + yol);
  await sayfa.waitForLoadState('networkidle');
  sayfa.kapat = () => baglam.close();
  return sayfa;
}

for (const [ad, yol] of Object.entries(SAYFALAR)) {
  test(`${ad}: açılır, hata yok, dış istek yok, mobile uygun`, async () => {
    const s = await ac(yol);
    assert.deepEqual(s.hatalar, []);
    assert.ok(s.istekler.length > 0);
    for (const u of s.istekler) assert.equal(new URL(u).hostname, '127.0.0.1', u);
    for (const [u, kod] of s.yanitlar) {
      if (!u.endsWith('/durum.json')) assert.ok(kod < 400, `${u} → ${kod}`);
    }
    assert.equal(await s.getAttribute('html', 'lang'), 'tr');
    assert.match(await s.title(), /VanBox/);
    assert.ok(await s.evaluate(() => [...document.styleSheets].some(x => x.href && x.href.endsWith('/tokens.css'))), 'tokens.css yok');
    const logo = s.locator('header a[href="/"] img:visible');
    assert.equal(await logo.count(), 1, 'VanBox logosu yok');
    assert.equal(await logo.getAttribute('alt'), 'VanBox');
    assert.ok(await logo.evaluate(i => i.complete && i.naturalWidth > 0), 'logo yüklenmedi');
    assert.ok(await s.locator('#tema-dugmesi').isVisible(), 'tema düğmesi yok');
    assert.ok(await s.locator('link[rel~="icon"]').count() > 0, 'favicon yok');
    assert.ok(await s.evaluate(() => document.documentElement.scrollWidth) <= 390, 'yatay kaydırma');
    assert.equal(await s.getByRole('link', { name: '← Ana sayfa' }).getAttribute('href'), '/');
    assert.equal(await s.getByRole('link', { name: 'Oyunlar', exact: true }).getAttribute('href'), '/oyunlar/');
    for (const el of await s.locator('a, button').all()) {
      if (!(await el.isVisible())) continue;
      if (await el.evaluate(e => e.classList.contains('hucre'))) continue; // 9×9 sudoku hücresi
      const k = await el.boundingBox();
      const ad2 = (await el.getAttribute('aria-label')) || (await el.innerText());
      assert.ok(k.height >= 44 && k.width >= 44, `${ad}: "${ad2}" ${k.width}×${k.height}`);
    }
    await s.kapat();
  });
}

test('oyunlar sayfasında dört oyun kartı', async () => {
  const s = await ac('/oyunlar/');
  const hrefler = await s.locator('a.oyun-karti').evaluateAll(l => l.map(a => a.getAttribute('href')));
  assert.deepEqual(hrefler, ['sudoku.html', 'uclu.html', 'hafiza.html', 'adam-asmaca.html']);
  assert.match(await s.locator('main').innerText(), /Sudoku[\s\S]*Üçle Patlat[\s\S]*Hafıza Kartları[\s\S]*Adam Asmaca/);
  await s.kapat();
});

test('ana sayfada Oyunlar bölümü dört oyuna bağlanır', async () => {
  const s = await ac('/');
  const basliklar = await s.locator('h2').allInnerTexts();
  const i = basliklar.indexOf('Oyunlar');
  assert.ok(i > basliklar.indexOf('Bilgi') && i < basliklar.indexOf('Kutu Durumu'), basliklar.join(','));
  const hrefler = await s.locator('#oyunlar a').evaluateAll(l => l.map(a => a.getAttribute('href')));
  assert.deepEqual(hrefler, ['/oyunlar/sudoku.html', '/oyunlar/uclu.html',
                             '/oyunlar/hafiza.html', '/oyunlar/adam-asmaca.html']);
  for (const a of await s.locator('#oyunlar a').all()) {
    const k = await a.boundingBox();
    assert.ok(k.height >= 44);
  }
  await s.kapat();
});

test('oyun sayfaları ana sayfadaki tema seçimini kullanır', async () => {
  for (const yol of Object.values(SAYFALAR)) {
    const s = await ac(yol, { colorScheme: 'light' });
    await s.evaluate(() => localStorage.setItem('vanbox:tema', 'koyu'));
    await s.reload();
    assert.equal(await s.getAttribute('html', 'data-tema'), 'koyu', yol);
    assert.equal(await s.evaluate(() => getComputedStyle(document.body).backgroundColor), 'rgb(16, 20, 24)', yol);
    await s.getByRole('button', { name: 'Açık tema' }).click();
    assert.equal(await s.evaluate(() => localStorage.getItem('vanbox:tema')), 'acik', yol);
    assert.equal(await s.evaluate(() => getComputedStyle(document.body).backgroundColor), 'rgb(247, 245, 241)', yol);
    await s.kapat();
  }
});

test('sudoku: yanlış rakam hata işareti alır, silince kalkar', async () => {
  const s = await ac('/oyunlar/sudoku.html');
  assert.equal(await s.locator('#tahta .hucre').count(), 81);
  const degerler = await s.locator('#tahta .hucre').evaluateAll(l => l.map(b => Number(b.dataset.deger || 0)));
  // Boş bir hücre ve aynı satırda verilmiş bir rakam bul
  let bos = -1, rakam = 0;
  for (let i = 0; i < 81 && bos < 0; i++) {
    if (degerler[i]) continue;
    const satir = degerler.slice(i - (i % 9), i - (i % 9) + 9).filter(Boolean);
    if (satir.length) { bos = i; rakam = satir[0]; }
  }
  assert.ok(bos >= 0);
  const hucre = s.locator(`#tahta .hucre[data-i="${bos}"]`);
  await hucre.click();
  await s.locator(`#rakamlar button[data-rakam="${rakam}"]`).click();
  assert.equal(await hucre.innerText(), String(rakam));
  assert.ok(await hucre.evaluate(e => e.classList.contains('hata')));
  await s.locator('#rakamlar button[data-rakam="0"]').click();
  assert.equal((await hucre.innerText()).trim(), '');
  assert.equal(await s.locator('#tahta .hata').count(), 0);
  // Fiziksel klavye
  await s.keyboard.press(String(rakam));
  assert.ok(await hucre.evaluate(e => e.classList.contains('hata')));
  await s.kapat();
});

test('sudoku: verilen hücre değiştirilemez', async () => {
  const s = await ac('/oyunlar/sudoku.html');
  const verilen = s.locator('#tahta .hucre.verilen').first();
  const once = await verilen.innerText();
  await verilen.click();
  await s.locator('#rakamlar button[data-rakam="0"]').click();
  assert.equal(await verilen.innerText(), once);
  await s.kapat();
});

async function ucluTahta(s) {
  const turler = await s.locator('#tahta .tas').evaluateAll(l => l.map(b => Number(b.dataset.tur)));
  return Array.from({ length: 8 }, (_, r) => turler.slice(r * 8, r * 8 + 8));
}
function gecerliTakas(t) {
  for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) {
    if (c < 7 && takasGecerliMi(t, [r, c], [r, c + 1])) return [[r, c], [r, c + 1]];
    if (r < 7 && takasGecerliMi(t, [r, c], [r + 1, c])) return [[r, c], [r + 1, c]];
  }
  return null;
}
const tas = (s, [r, c]) => s.locator(`#tahta .tas[data-r="${r}"][data-c="${c}"]`);

test('üçle patlat: dokun-dokun takası puan verir, hamle azalır', async () => {
  const s = await ac('/oyunlar/uclu.html', { reducedMotion: 'reduce' });
  assert.equal(await s.locator('#tahta .tas').count(), 64);
  assert.equal(await s.locator('#hamle').innerText(), '30');
  const [a, b] = gecerliTakas(await ucluTahta(s));
  await tas(s, a).click();
  assert.equal(await tas(s, a).getAttribute('aria-pressed'), 'true');
  await tas(s, b).click();
  await s.waitForFunction(() => document.querySelector('#hamle').textContent === '29');
  await s.waitForFunction(() => Number(document.querySelector('#puan').textContent) >= 30);
  assert.deepEqual(s.hatalar, []);
  await s.kapat();
});

test('üçle patlat: geçersiz takas hamle harcamaz', async () => {
  const s = await ac('/oyunlar/uclu.html', { reducedMotion: 'reduce' });
  const t = await ucluTahta(s);
  let ab = null;
  for (let r = 0; r < 8 && !ab; r++) for (let c = 0; c < 7 && !ab; c++)
    if (!takasGecerliMi(t, [r, c], [r, c + 1])) ab = [[r, c], [r, c + 1]];
  await tas(s, ab[0]).click();
  await tas(s, ab[1]).click();
  await s.waitForTimeout(300);
  assert.equal(await s.locator('#hamle').innerText(), '30');
  assert.deepEqual(await ucluTahta(s), t);
  await s.kapat();
});

test('üçle patlat: kaydırarak takas', async () => {
  const s = await ac('/oyunlar/uclu.html', { reducedMotion: 'reduce' });
  const [a, b] = gecerliTakas(await ucluTahta(s));
  const ka = await tas(s, a).boundingBox();
  const kb = await tas(s, b).boundingBox();
  const x = ka.x + ka.width / 2, y = ka.y + ka.height / 2;
  await s.mouse.move(x, y);
  await s.mouse.down();
  await s.mouse.move(x + (kb.x - ka.x) * 0.6, y + (kb.y - ka.y) * 0.6, { steps: 5 });
  await s.mouse.up();
  await s.waitForFunction(() => document.querySelector('#hamle').textContent === '29');
  await s.kapat();
});

test('hafıza: iki kart açılınca hamle sayılır; zor seviye 24 kart', async () => {
  const s = await ac('/oyunlar/hafiza.html', { reducedMotion: 'reduce' });
  const kartlar = s.locator('#kartlar .kart');
  assert.equal(await kartlar.count(), 16);
  assert.equal(await s.locator('#hamle').innerText(), '0');
  await kartlar.nth(0).click();
  await kartlar.nth(1).click();
  assert.equal(await s.locator('#hamle').innerText(), '1');
  await s.getByRole('button', { name: 'Zor' }).click();
  assert.equal(await kartlar.count(), 24);
  assert.equal(await s.locator('#hamle').innerText(), '0');
  assert.ok(await s.evaluate(() => document.documentElement.scrollWidth) <= 390);
  await s.kapat();
});

test('adam asmaca: basılan harf devre dışı kalır; i → İ', async () => {
  const s = await ac('/oyunlar/adam-asmaca.html');
  assert.equal(await s.locator('#klavye button').count(), 29);
  const a = s.locator('#klavye button[data-harf="A"]');
  await a.click();
  assert.ok(await a.isDisabled());
  await s.keyboard.press('i');
  assert.ok(await s.locator('#klavye button[data-harf="İ"]').isDisabled());
  assert.ok(!(await s.locator('#klavye button[data-harf="I"]').isDisabled()));
  await s.kapat();
});

const KIT_TASLARI = JSON.parse(fs.readFileSync(
  path.join(burasi, '..', '..', 'tasarim', 'VanBox_Kit', 'game', 'tiles.json'), 'utf8'));

test('üçle patlat: taş eşlemesi tasarım kitindeki tiles.json ile aynı', () => {
  assert.equal(TASLAR.length, 6);
  assert.deepEqual(TASLAR.map(t => [t.id, t.ad, t.svg, t.mono]),
                   KIT_TASLARI.map(t => [t.id, t.label, t.svg, t.mono]));
  for (const t of TASLAR) {
    for (const f of [t.svg, t.mono]) {
      const kopya = path.join(www, 'oyunlar', 'taslar', f);
      assert.ok(fs.existsSync(kopya), f);
      const kit = path.join(burasi, '..', '..', 'tasarim', 'VanBox_Kit', 'game', f);
      assert.equal(fs.readFileSync(kopya, 'utf8'), fs.readFileSync(kit, 'utf8'), f);
    }
  }
});

async function tasGorselleri(s) {
  return s.locator('#tahta .tas').evaluateAll(l => l.map(b => {
    const img = b.querySelector('img');
    return { tur: Number(b.dataset.tur), id: b.dataset.tas, src: img.getAttribute('src'),
             yuklendi: img.complete && img.naturalWidth > 0, ad: b.getAttribute('aria-label') };
  }));
}

function turBasinaTek(liste, alan) {
  const harita = new Map();
  for (const x of liste) {
    if (!harita.has(x.tur)) harita.set(x.tur, x[alan]);
    assert.equal(harita.get(x.tur), x[alan], `tür ${x.tur} için farklı ${alan}`);
  }
  return harita;
}

test('üçle patlat: altı farklı kamp taşı görseli', async () => {
  const s = await ac('/oyunlar/uclu.html', { reducedMotion: 'reduce' });
  await s.evaluate(() => localStorage.removeItem('oyun:uclu:tekRenk'));
  await s.reload();
  await s.waitForLoadState('networkidle');
  const g = await tasGorselleri(s);
  assert.equal(g.length, 64);
  assert.ok(g.every(x => x.yuklendi), 'yüklenmeyen taş görseli var');
  const srcler = turBasinaTek(g, 'src');
  const idler = turBasinaTek(g, 'id');
  for (const [tur, src] of srcler) {
    assert.equal(src, '/oyunlar/taslar/' + TASLAR[tur].svg);
    assert.equal(idler.get(tur), TASLAR[tur].id);
  }
  assert.equal(new Set(srcler.values()).size, srcler.size);
  for (const x of g) assert.match(x.ad, new RegExp(`: ${TASLAR[x.tur].ad}$`));
  // Küçük hücrede de okunur boyutta
  const k = await s.locator('#tahta .tas img').first().boundingBox();
  assert.ok(k.width >= 32 && k.height >= 32, `${k.width}×${k.height}`);
  await s.kapat();
});

test('üçle patlat: "Tek renk" seçeneği mono taşlara geçer ve kalıcıdır', async () => {
  const s = await ac('/oyunlar/uclu.html', { reducedMotion: 'reduce' });
  await s.evaluate(() => localStorage.removeItem('oyun:uclu:tekRenk'));
  await s.reload();
  const once = await ucluTahta(s);
  const dugme = s.getByRole('button', { name: 'Tek renk' });
  assert.equal(await dugme.getAttribute('aria-pressed'), 'false');
  await dugme.click();
  assert.equal(await dugme.getAttribute('aria-pressed'), 'true');
  assert.deepEqual(await ucluTahta(s), once, 'tek renk tahtayı değiştirmemeli');
  await s.waitForLoadState('networkidle');
  let g = await tasGorselleri(s);
  const srcler = turBasinaTek(g, 'src');
  for (const [tur, src] of srcler) assert.equal(src, '/oyunlar/taslar/' + TASLAR[tur].mono);
  assert.ok(g.every(x => x.yuklendi));
  assert.equal(await s.evaluate(() => localStorage.getItem('oyun:uclu:tekRenk')), '1');
  await s.reload();
  await s.waitForLoadState('networkidle');
  assert.equal(await s.getByRole('button', { name: 'Tek renk' }).getAttribute('aria-pressed'), 'true');
  g = await tasGorselleri(s);
  assert.ok(g.every(x => x.src.endsWith('-mono.svg')));
  await s.getByRole('button', { name: 'Tek renk' }).click();
  assert.equal(await s.evaluate(() => localStorage.getItem('oyun:uclu:tekRenk')), '0');
  g = await tasGorselleri(s);
  assert.ok(g.every(x => !x.src.endsWith('-mono.svg')));
  await s.kapat();
});
