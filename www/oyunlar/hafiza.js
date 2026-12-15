const ANAHTAR = 'oyun:hafiza:enIyi';
const CIFT = { kolay: 8, zor: 12 };
const ADLAR = ['güneş', 'ay', 'yıldız', 'kalp', 'ev', 'ağaç', 'balık', 'çiçek', 'şemsiye', 'damla', 'nota', 'elma'];
const SVG = 'http://www.w3.org/2000/svg';

const kartlarEl = document.getElementById('kartlar');
const hamleEl = document.getElementById('hamle');
const bulunanEl = document.getElementById('bulunan');
const enIyiEl = document.getElementById('en-iyi');
const mesajEl = document.getElementById('mesaj');
const zorlukDugmeleri = document.querySelectorAll('[data-zorluk]');
const azHareket = matchMedia('(prefers-reduced-motion: reduce)');

let zorluk = 'kolay', kartlar = [], acik = [], hamle = 0, bulunan = 0, kilit = false, oyunNo = 0;

function enIyiler() {
  try { return JSON.parse(localStorage.getItem(ANAHTAR)) || {}; } catch { return {}; }
}
function enIyiKaydet(d) {
  try { localStorage.setItem(ANAHTAR, JSON.stringify(d)); } catch { /* depolama kapalı */ }
}

function karistir(dizi) {
  for (let i = dizi.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [dizi[i], dizi[j]] = [dizi[j], dizi[i]];
  }
  return dizi;
}

function kartYap(sembol, sira) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'kart';
  const ic = document.createElement('span');
  ic.className = 'ic';
  const arka = document.createElement('span');
  arka.className = 'arka';
  arka.textContent = '?';
  const yuz = document.createElement('span');
  yuz.className = 'yuz';
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(SVG, 'use');
  use.setAttribute('href', '#s-' + sembol);
  svg.appendChild(use);
  yuz.appendChild(svg);
  ic.append(arka, yuz);
  b.appendChild(ic);
  const kart = { b, sembol, sira, acik: false, eslesti: false };
  b.addEventListener('click', () => ac(kart));
  return kart;
}

function kartCiz(k) {
  k.b.classList.toggle('acik', k.acik || k.eslesti);
  k.b.classList.toggle('eslesti', k.eslesti);
  k.b.setAttribute('aria-label', `Kart ${k.sira + 1}: ` +
    (k.eslesti ? ADLAR[k.sembol] + ', eşleşti' : k.acik ? ADLAR[k.sembol] : 'kapalı'));
}

function skorCiz() {
  hamleEl.textContent = String(hamle);
  bulunanEl.textContent = `${bulunan}/${CIFT[zorluk]}`;
  const e = enIyiler()[zorluk];
  enIyiEl.textContent = typeof e === 'number' ? String(e) : '—';
}

function bitti() {
  const d = enIyiler();
  const rekor = typeof d[zorluk] !== 'number' || hamle < d[zorluk];
  if (rekor) { d[zorluk] = hamle; enIyiKaydet(d); }
  skorCiz();
  mesajEl.textContent = `Tebrikler! Tüm eşleri ${hamle} hamlede buldunuz.` + (rekor ? ' Yeni rekor!' : '');
  mesajEl.hidden = false;
}

function ac(k) {
  if (kilit || k.acik || k.eslesti) return;
  k.acik = true;
  acik.push(k);
  kartCiz(k);
  if (acik.length < 2) return;
  hamle++;
  const [a, b] = acik;
  if (a.sembol === b.sembol) {
    a.eslesti = b.eslesti = true;
    a.acik = b.acik = false;
    acik = [];
    bulunan++;
    kartCiz(a); kartCiz(b);
    skorCiz();
    if (bulunan === CIFT[zorluk]) bitti();
    return;
  }
  skorCiz();
  kilit = true;
  const oyun = oyunNo;
  setTimeout(() => {
    if (oyun !== oyunNo) return;
    a.acik = b.acik = false;
    acik = [];
    kilit = false;
    kartCiz(a); kartCiz(b);
  }, azHareket.matches ? 700 : 1000);
}

function yeniOyun() {
  oyunNo++;
  acik = []; hamle = 0; bulunan = 0; kilit = false;
  const n = CIFT[zorluk];
  const semboller = karistir([...Array(ADLAR.length).keys()]).slice(0, n);
  kartlar = karistir([...semboller, ...semboller]).map((s, i) => kartYap(s, i));
  kartlarEl.replaceChildren(...kartlar.map(k => k.b));
  kartlarEl.classList.toggle('zor', zorluk === 'zor');
  kartlar.forEach(kartCiz);
  zorlukDugmeleri.forEach(d => d.setAttribute('aria-pressed', d.dataset.zorluk === zorluk ? 'true' : 'false'));
  mesajEl.hidden = true;
  skorCiz();
}

zorlukDugmeleri.forEach(d => d.addEventListener('click', () => { zorluk = d.dataset.zorluk; yeniOyun(); }));
document.getElementById('yeniden').addEventListener('click', yeniOyun);
yeniOyun();
