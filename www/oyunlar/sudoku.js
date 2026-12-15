import { bulmacaUret, hataliHucreler } from './sudoku-mantik.js';

const ANAHTAR = 'oyun:sudoku:enIyi';
const tahtaEl = document.getElementById('tahta');
const sureEl = document.getElementById('sure');
const enIyiEl = document.getElementById('en-iyi');
const mesajEl = document.getElementById('mesaj');
const zorlukDugmeleri = document.querySelectorAll('[data-zorluk]');

let zorluk = 'kolay';
let bulmaca, cozum, tahta, secili = -1, baslangic = 0, bitti = false;
const hucreler = [];

function enIyiler() {
  try { return JSON.parse(localStorage.getItem(ANAHTAR)) || {}; } catch { return {}; }
}
function enIyiKaydet(d) {
  try { localStorage.setItem(ANAHTAR, JSON.stringify(d)); } catch { /* depolama kapalı */ }
}
function sureYaz(sn) {
  const d = Math.floor(sn / 60), s = sn % 60;
  return String(d).padStart(2, '0') + ':' + String(s).padStart(2, '0');
}
function gecenSure() { return Math.floor((Date.now() - baslangic) / 1000); }

function enIyiGoster() {
  const sn = enIyiler()[zorluk];
  enIyiEl.textContent = typeof sn === 'number' ? sureYaz(sn) : '—';
}

for (let i = 0; i < 81; i++) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'hucre';
  b.dataset.i = i;
  b.dataset.r = Math.floor(i / 9);
  b.dataset.c = i % 9;
  b.addEventListener('click', () => { secili = i; ciz(); });
  tahtaEl.appendChild(b);
  hucreler.push(b);
}

const ayniBirim = (a, b) =>
  Math.floor(a / 9) === Math.floor(b / 9) || a % 9 === b % 9 ||
  (Math.floor(a / 27) === Math.floor(b / 27) && Math.floor((a % 9) / 3) === Math.floor((b % 9) / 3));

function ciz() {
  const hatali = hataliHucreler(tahta);
  const seciliDeger = secili >= 0 ? tahta[secili] : 0;
  hucreler.forEach((b, i) => {
    const v = tahta[i];
    const verilen = bulmaca[i] !== 0;
    const hata = hatali.has(i) || (!verilen && v !== 0 && v !== cozum[i]);
    b.textContent = v ? String(v) : '';
    b.dataset.deger = v ? String(v) : '';
    b.classList.toggle('verilen', verilen);
    b.classList.toggle('hata', hata);
    b.classList.toggle('secili', i === secili);
    b.classList.toggle('vurgulu', secili >= 0 && i !== secili && ayniBirim(i, secili));
    b.classList.toggle('ayni', seciliDeger !== 0 && i !== secili && v === seciliDeger);
    b.setAttribute('aria-label', `Satır ${Math.floor(i / 9) + 1}, sütun ${i % 9 + 1}: ` +
      (v ? v : 'boş') + (verilen ? ', verilen' : '') + (hata ? ', hatalı' : ''));
    b.setAttribute('aria-pressed', i === secili ? 'true' : 'false');
  });
}

function yeni() {
  ({ bulmaca, cozum } = bulmacaUret(zorluk));
  tahta = bulmaca.slice();
  secili = -1;
  bitti = false;
  baslangic = Date.now();
  sureEl.textContent = '00:00';
  mesajEl.hidden = true;
  zorlukDugmeleri.forEach(d => d.setAttribute('aria-pressed', d.dataset.zorluk === zorluk ? 'true' : 'false'));
  enIyiGoster();
  ciz();
}

function kazandi() {
  bitti = true;
  const sn = gecenSure();
  sureEl.textContent = sureYaz(sn);
  const d = enIyiler();
  const rekor = typeof d[zorluk] !== 'number' || sn < d[zorluk];
  if (rekor) { d[zorluk] = sn; enIyiKaydet(d); }
  enIyiGoster();
  mesajEl.textContent = `Tebrikler! Bulmacayı ${sureYaz(sn)} sürede çözdünüz.` + (rekor ? ' Yeni rekor!' : '');
  mesajEl.hidden = false;
}

function rakamGir(v) {
  if (bitti || secili < 0 || bulmaca[secili] !== 0) return;
  tahta[secili] = v;
  ciz();
  if (tahta.every((x, i) => x === cozum[i])) kazandi();
}

document.getElementById('rakamlar').addEventListener('click', e => {
  const d = e.target.closest('[data-rakam]');
  if (d) rakamGir(Number(d.dataset.rakam));
});

document.addEventListener('keydown', e => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (/^[1-9]$/.test(e.key)) { rakamGir(Number(e.key)); e.preventDefault(); return; }
  if (e.key === '0' || e.key === 'Backspace' || e.key === 'Delete') { rakamGir(0); e.preventDefault(); return; }
  const yon = { ArrowUp: -9, ArrowDown: 9, ArrowLeft: -1, ArrowRight: 1 }[e.key];
  if (yon === undefined) return;
  e.preventDefault();
  if (secili < 0) secili = 0;
  else {
    const s = secili + yon;
    if (s >= 0 && s < 81 && (Math.abs(yon) === 9 || Math.floor(s / 9) === Math.floor(secili / 9))) secili = s;
  }
  ciz();
  hucreler[secili].focus();
});

zorlukDugmeleri.forEach(d => d.addEventListener('click', () => { zorluk = d.dataset.zorluk; yeni(); }));
document.getElementById('yeni').addEventListener('click', yeni);

setInterval(() => { if (!bitti && bulmaca) sureEl.textContent = sureYaz(gecenSure()); }, 1000);

yeni();
