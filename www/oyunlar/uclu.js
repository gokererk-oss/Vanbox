import { BOYUT, yeniTahta, takasGecerliMi, birAdim, hamleVarMi } from './uclu-mantik.js';

const ANAHTAR = 'oyun:uclu:enIyi';
const HAMLE = 30;
const ADLAR = ['turuncu daire', 'mavi kare', 'yeşil üçgen', 'mor elmas', 'sarı yıldız', 'kırmızı kalp'];
const SVG = 'http://www.w3.org/2000/svg';

const tahtaEl = document.getElementById('tahta');
const puanEl = document.getElementById('puan');
const hamleEl = document.getElementById('hamle');
const enIyiEl = document.getElementById('en-iyi');
const zincirEl = document.getElementById('zincir');
const mesajEl = document.getElementById('mesaj');
const azHareket = matchMedia('(prefers-reduced-motion: reduce)');

let tahta, puan, hamle, secili, mesgul, bitti, oyunNo = 0;
const taslar = []; // taslar[r][c] = düğme

function enIyi() {
  try { return Number(localStorage.getItem(ANAHTAR)) || 0; } catch { return 0; }
}
function enIyiKaydet(p) {
  try { localStorage.setItem(ANAHTAR, String(p)); } catch { /* depolama kapalı */ }
}
const bekle = ms => new Promise(r => setTimeout(r, azHareket.matches ? 0 : ms));

for (let r = 0; r < BOYUT; r++) {
  taslar.push([]);
  for (let c = 0; c < BOYUT; c++) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'tas';
    b.dataset.r = r;
    b.dataset.c = c;
    const svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('aria-hidden', 'true');
    svg.appendChild(document.createElementNS(SVG, 'use'));
    b.appendChild(svg);
    tahtaEl.appendChild(b);
    taslar[r].push(b);
  }
}

function ciz() {
  for (let r = 0; r < BOYUT; r++) {
    for (let c = 0; c < BOYUT; c++) {
      const b = taslar[r][c], tur = tahta[r][c];
      b.dataset.tur = tur;
      b.firstChild.firstChild.setAttribute('href', '#tas-' + tur);
      b.setAttribute('aria-label', `Satır ${r + 1}, sütun ${c + 1}: ${ADLAR[tur]}`);
      b.setAttribute('aria-pressed', secili && secili[0] === r && secili[1] === c ? 'true' : 'false');
    }
  }
  puanEl.textContent = String(puan);
  hamleEl.textContent = String(hamle);
  enIyiEl.textContent = String(Math.max(enIyi(), 0));
}

function svgDe(r, c) { return taslar[r][c].firstChild; }

async function takasAnimasyonu(a, b) {
  if (azHareket.matches) return;
  const w = taslar[0][0].offsetWidth;
  const dx = (b[1] - a[1]) * w, dy = (b[0] - a[0]) * w;
  const sa = svgDe(...a), sb = svgDe(...b);
  for (const s of [sa, sb]) s.style.transition = 'transform 160ms ease-in-out';
  sa.style.transform = `translate(${dx}px, ${dy}px)`;
  sb.style.transform = `translate(${-dx}px, ${-dy}px)`;
  await bekle(170);
  for (const s of [sa, sb]) { s.style.transition = 'none'; s.style.transform = ''; }
}

async function sallan(a, b) {
  for (const k of [a, b]) taslar[k[0]][k[1]].classList.add('sallan');
  await bekle(310);
  for (const k of [a, b]) taslar[k[0]][k[1]].classList.remove('sallan');
}

async function patlat(liste) {
  for (const [r, c] of liste) taslar[r][c].classList.add('patliyor');
  await bekle(230);
  for (const [r, c] of liste) taslar[r][c].classList.remove('patliyor');
}

async function dusur(dusus) {
  if (azHareket.matches) return;
  const hareketli = [];
  for (let r = 0; r < BOYUT; r++) {
    for (let c = 0; c < BOYUT; c++) {
      if (!dusus[r][c]) continue;
      const s = svgDe(r, c);
      s.style.transition = 'none';
      s.style.transform = `translateY(${-dusus[r][c] * 125}%)`;
      hareketli.push(s);
    }
  }
  void tahtaEl.offsetHeight; // başlangıç konumunu uygula
  for (const s of hareketli) {
    s.style.transition = 'transform 240ms ease-in';
    s.style.transform = '';
  }
  await bekle(250);
  for (const s of hareketli) s.style.transition = 'none';
}

function bitir() {
  bitti = true;
  const rekor = puan > enIyi();
  if (rekor) enIyiKaydet(puan);
  ciz();
  mesajEl.textContent = `Oyun bitti! Puanınız: ${puan}.` + (rekor && puan > 0 ? ' Yeni rekor!' : '');
  mesajEl.hidden = false;
}

async function takasYap(a, b) {
  if (mesgul || bitti) return;
  secili = null;
  if (!takasGecerliMi(tahta, a, b)) {
    ciz();
    mesgul = true;
    await sallan(a, b);
    mesgul = false;
    return;
  }
  mesgul = true;
  const oyun = oyunNo;
  ciz();
  await takasAnimasyonu(a, b);
  if (oyun !== oyunNo) return; // bu arada yeniden başlatıldı
  [tahta[a[0]][a[1]], tahta[b[0]][b[1]]] = [tahta[b[0]][b[1]], tahta[a[0]][a[1]]];
  hamle--;
  ciz();
  let zincir = 0;
  for (;;) {
    const adim = birAdim(tahta, zincir + 1);
    if (!adim) break;
    zincir++;
    if (zincir > 1) zincirEl.textContent = `Zincir ×${zincir}!`;
    await patlat(adim.patlayan);
    if (oyun !== oyunNo) return;
    tahta = adim.tahta;
    puan += adim.puan;
    ciz();
    await dusur(adim.dusus);
    if (oyun !== oyunNo) return;
  }
  await bekle(zincir > 1 ? 400 : 0);
  if (oyun !== oyunNo) return;
  zincirEl.textContent = '';
  if (hamle <= 0) bitir();
  else if (!hamleVarMi(tahta)) {
    tahta = yeniTahta();
    zincirEl.textContent = 'Hamle kalmadı, taşlar karıştırıldı.';
    ciz();
  }
  mesgul = false;
}

const komsu = (a, b) => Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) === 1;
function konum(el) {
  const b = el && el.closest('.tas');
  return b ? [Number(b.dataset.r), Number(b.dataset.c)] : null;
}

// Dokun-dokun: önce taş seç, sonra komşusuna dokun
let kaydirildi = false;
tahtaEl.addEventListener('click', e => {
  if (kaydirildi) { kaydirildi = false; return; }
  const k = konum(e.target);
  if (!k || mesgul || bitti) return;
  if (secili && secili[0] === k[0] && secili[1] === k[1]) secili = null;
  else if (secili && komsu(secili, k)) { takasYap(secili, k); return; }
  else secili = k;
  ciz();
});

// Kaydırma: taşı komşusuna doğru sürükle
let baslangic = null;
tahtaEl.addEventListener('pointerdown', e => {
  kaydirildi = false;
  const k = konum(e.target);
  baslangic = k ? { k, x: e.clientX, y: e.clientY, id: e.pointerId } : null;
});
tahtaEl.addEventListener('pointermove', e => {
  if (!baslangic || e.pointerId !== baslangic.id) return;
  const dx = e.clientX - baslangic.x, dy = e.clientY - baslangic.y;
  const esik = taslar[0][0].offsetWidth * 0.35;
  if (Math.max(Math.abs(dx), Math.abs(dy)) < esik) return;
  const [r, c] = baslangic.k;
  const hedef = Math.abs(dx) > Math.abs(dy) ? [r, c + Math.sign(dx)] : [r + Math.sign(dy), c];
  baslangic = null;
  kaydirildi = true;
  if (hedef[0] < 0 || hedef[0] >= BOYUT || hedef[1] < 0 || hedef[1] >= BOYUT) return;
  takasYap([r, c], hedef);
});
const birak = () => { baslangic = null; };
tahtaEl.addEventListener('pointerup', birak);
tahtaEl.addEventListener('pointercancel', birak);

function yeniOyun() {
  oyunNo++;
  tahta = yeniTahta();
  puan = 0;
  hamle = HAMLE;
  secili = null;
  mesgul = false;
  bitti = false;
  mesajEl.hidden = true;
  zincirEl.textContent = '';
  ciz();
}

document.getElementById('yeniden').addEventListener('click', yeniOyun);
yeniOyun();
