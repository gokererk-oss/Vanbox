import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { takasGecerliMi } from '../../www/oyunlar/uclu-mantik.js';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const burasi = path.dirname(fileURLToPath(import.meta.url));
const www = path.join(burasi, '..', '..', 'www');
const TIPLER = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript' };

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
    assert.equal(await s.getAttribute('html', 'lang'), 'tr');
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

test('ana sayfada Oyunlar bölümü ve /oyunlar/ bağlantısı', async () => {
  const s = await ac('/');
  const basliklar = await s.locator('h2').allInnerTexts();
  const i = basliklar.indexOf('Oyunlar');
  assert.ok(i > basliklar.indexOf('Bilgi') && i < basliklar.indexOf('Kutu Durumu'), basliklar.join(','));
  assert.equal(await s.locator('#oyun-dugmesi').getAttribute('href'), '/oyunlar/');
  const k = await s.locator('#oyun-dugmesi').boundingBox();
  assert.ok(k.height >= 44);
  await s.kapat();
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
