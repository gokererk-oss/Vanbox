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
const TIPLER = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript' };
let fikstur = null; // dosya adı ya da null (404)

const sunucu = http.createServer((q, s) => {
  const yol = new URL(q.url, 'http://x').pathname;
  if (yol === '/durum.json') {
    if (!fikstur) { s.writeHead(404); return s.end(); }
    s.writeHead(200, { 'Content-Type': 'application/json' });
    return s.end(fs.readFileSync(path.join(burasi, fikstur)));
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

async function ac(f, vp = { width: 390, height: 844 }, istekler) {
  fikstur = f;
  const sayfa = await tarayici.newPage({ viewport: vp });
  if (istekler) sayfa.on('request', r => istekler.push(r.url()));
  await sayfa.goto(taban + '/');
  if (f) await sayfa.waitForSelector('#durum-guncelleme:not([hidden])');
  else await sayfa.waitForSelector('#durum-hata:not([hidden])');
  return sayfa;
}

test('başlık ve bölümler', async () => {
  const s = await ac('durum-ornek.json');
  assert.equal(await s.locator('h1').innerText(), 'Aile Kutusu');
  for (const b of ['Bilgi', 'Filmler ve Diziler', 'Kutu Durumu'])
    assert.ok(await s.getByRole('heading', { name: b }).isVisible(), b);
  await s.close();
});

test('kitap kartları', async () => {
  const s = await ac('durum-ornek.json');
  const kartlar = s.locator('#kitaplar a.kart');
  assert.equal(await kartlar.count(), 3);
  assert.equal(await kartlar.first().getAttribute('href'), '/wiki/content/wikipedia_tr_all_maxi_2026-10');
  assert.match(await kartlar.first().innerText(), /Vikipedi/);
  assert.match(await kartlar.first().innerText(), /Türkçe/);
  assert.match(await kartlar.nth(2).innerText(), /Çok dilli/);
  assert.equal(await s.getByRole('link', { name: /Tüm arşivler/ }).getAttribute('href'), '/wiki/');
  await s.close();
});

test('film düğmesi', async () => {
  const s = await ac('durum-ornek.json');
  assert.equal(await s.locator('#film-dugmesi').getAttribute('href'), '/jellyfin/');
  await s.close();
});

test('uyarılar', async () => {
  let s = await ac('durum-uyarili.json');
  assert.ok(await s.locator('#uyarilar').isVisible());
  assert.match(await s.locator('#uyarilar').innerText(), /Disk dolmak üzere \(%93 dolu\)\./);
  await s.close();
  s = await ac('durum-ornek.json');
  assert.ok(!(await s.locator('#uyarilar').isVisible()));
  await s.close();
});

test('durum satırları', async () => {
  const s = await ac('durum-ornek.json');
  const metin = await s.locator('#durum-kutusu').innerText();
  assert.match(metin, /1,2 TB boş/);
  assert.match(metin, /47,5\s*°C/);
  assert.match(metin, /Güncellendi: \d\d:\d\d/);
  assert.doesNotMatch(metin, /voltaj/i);
  await s.close();
});

test('video kuyruğu', async () => {
  const s = await ac('durum-ornek.json');
  const metin = await s.locator('#durum-kutusu').innerText();
  assert.match(metin, /2 video hazırlanıyor/);
  assert.match(metin, /Friends S01E01\.mkv/);
  await s.close();
});

test('durum alınamazsa', async () => {
  const s = await ac(null);
  assert.match(await s.locator('#durum-hata').innerText(), /Durum bilgisi alınamadı/);
  assert.equal(await s.locator('#film-dugmesi').getAttribute('href'), '/jellyfin/');
  assert.equal(await s.getByRole('link', { name: /Tüm arşivler/ }).getAttribute('href'), '/wiki/');
  await s.close();
});

test('mobil', async () => {
  const s = await ac('durum-uyarili.json');
  assert.ok(await s.evaluate(() => document.documentElement.scrollWidth) <= 390);
  for (const a of await s.locator('a').all()) {
    if (!(await a.isVisible())) continue;
    const kutu = await a.boundingBox();
    assert.ok(kutu.height >= 44, `${await a.innerText()} yüksekliği ${kutu.height}`);
  }
  await s.close();
});

test('dış kaynak yok', async () => {
  const istekler = [];
  const s = await ac('durum-uyarili.json', undefined, istekler);
  assert.ok(istekler.length > 0);
  for (const u of istekler) assert.equal(new URL(u).hostname, '127.0.0.1', u);
  await s.close();
});

test('dosya adı HTML olarak yorumlanmaz', async () => {
  const d = JSON.parse(fs.readFileSync(path.join(burasi, 'durum-ornek.json'), 'utf8'));
  d.video.isleniyor = '<img src=x onerror="window.pwn=1">.mkv';
  fs.writeFileSync(path.join(burasi, '.gecici.json'), JSON.stringify(d));
  const s = await ac('.gecici.json');
  assert.equal(await s.evaluate(() => window.pwn), undefined);
  assert.match(await s.locator('#durum-kutusu').innerText(), /<img src=x/);
  await s.close();
  fs.unlinkSync(path.join(burasi, '.gecici.json'));
});
