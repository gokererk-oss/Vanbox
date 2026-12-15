import { KELIMELER } from './kelimeler.js';

const ANAHTAR = 'oyun:adam-asmaca:enIyi';
const ALFABE = [...'ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ'];
const HAK = 6;

const kelimeEl = document.getElementById('kelime');
const klavyeEl = document.getElementById('klavye');
const hakEl = document.getElementById('hak');
const seriEl = document.getElementById('seri');
const enIyiEl = document.getElementById('en-iyi');
const mesajEl = document.getElementById('mesaj');
const parcalar = document.querySelectorAll('#cizim .parca');

let kelime = '', tahminler = new Set(), yanlis = 0, bitti = false, seri = 0;
const tuslar = new Map();

function enIyi() {
  try { return Number(localStorage.getItem(ANAHTAR)) || 0; } catch { return 0; }
}
function enIyiKaydet(n) {
  try { localStorage.setItem(ANAHTAR, String(n)); } catch { /* depolama kapalı */ }
}

for (const h of ALFABE) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'dugme';
  b.dataset.harf = h;
  b.textContent = h;
  b.addEventListener('click', () => tahmin(h));
  klavyeEl.appendChild(b);
  tuslar.set(h, b);
}

function ciz() {
  const harfler = [...kelime];
  kelimeEl.replaceChildren(...harfler.map(h => {
    const s = document.createElement('span');
    const bilindi = tahminler.has(h);
    s.textContent = bilindi || bitti ? h : '';
    if (!bilindi) s.className = 'eksik';
    return s;
  }));
  kelimeEl.setAttribute('aria-label', 'Kelime: ' +
    harfler.map(h => (tahminler.has(h) ? h : 'boş')).join(', '));
  parcalar.forEach((p, i) => p.classList.toggle('gorunur', i < yanlis));
  hakEl.textContent = String(HAK - yanlis);
  seriEl.textContent = String(seri);
  enIyiEl.textContent = String(enIyi());
  for (const [h, b] of tuslar) {
    b.disabled = bitti || tahminler.has(h);
    b.classList.toggle('dogru', tahminler.has(h) && kelime.includes(h));
    b.classList.toggle('yanlis', tahminler.has(h) && !kelime.includes(h));
  }
}

function tahmin(h) {
  if (bitti || tahminler.has(h)) return;
  tahminler.add(h);
  if (!kelime.includes(h)) yanlis++;
  const kazandi = [...kelime].every(x => tahminler.has(x));
  if (kazandi || yanlis >= HAK) {
    bitti = true;
    kelimeEl.classList.toggle('kayip', !kazandi);
    if (kazandi) {
      seri++;
      const rekor = seri > enIyi();
      if (rekor) enIyiKaydet(seri);
      mesajEl.textContent = 'Bravo! Kelimeyi buldunuz.' + (rekor && seri > 1 ? ' Yeni rekor seri!' : '');
      mesajEl.className = 'mesaj';
    } else {
      seri = 0;
      mesajEl.textContent = `Olmadı! Kelime: ${kelime}`;
      mesajEl.className = 'mesaj kotu';
    }
    mesajEl.hidden = false;
  }
  ciz();
}

function yeniKelime() {
  if (!bitti && tahminler.size) seri = 0; // yarıda bırakılan kelime seriyi bozar
  let k;
  do { k = KELIMELER[Math.floor(Math.random() * KELIMELER.length)]; } while (k === kelime);
  kelime = k;
  tahminler = new Set();
  yanlis = 0;
  bitti = false;
  kelimeEl.classList.remove('kayip');
  mesajEl.hidden = true;
  ciz();
}

document.addEventListener('keydown', e => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.key.length !== 1) return;
  const h = e.key.toLocaleUpperCase('tr');
  if (!tuslar.has(h)) return;
  e.preventDefault();
  tahmin(h);
});
document.getElementById('yeni').addEventListener('click', yeniKelime);
yeniKelime();
