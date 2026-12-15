// Üçle Patlat mantığı (DOM'a dokunmaz; tarayıcıda ve Node'da çalışır).
// Tahta: 8×8 dizi, tahta[satir][sutun] = taş türü (0..5).

export const BOYUT = 8;
export const TUR_SAYISI = 6;

const kopya = t => t.map(s => s.slice());
const rastgeleTur = rastgele => Math.floor(rastgele() * TUR_SAYISI) % TUR_SAYISI;

export function eslesmeleriBul(tahta) {
  const isaret = Array.from({ length: BOYUT }, () => new Array(BOYUT).fill(false));
  for (let r = 0; r < BOYUT; r++) {
    for (let c = 0; c < BOYUT;) {
      let son = c + 1;
      while (son < BOYUT && tahta[r][son] === tahta[r][c]) son++;
      if (son - c >= 3 && tahta[r][c] >= 0) for (let k = c; k < son; k++) isaret[r][k] = true;
      c = son;
    }
  }
  for (let c = 0; c < BOYUT; c++) {
    for (let r = 0; r < BOYUT;) {
      let son = r + 1;
      while (son < BOYUT && tahta[son][c] === tahta[r][c]) son++;
      if (son - r >= 3 && tahta[r][c] >= 0) for (let k = r; k < son; k++) isaret[k][c] = true;
      r = son;
    }
  }
  const sonuc = [];
  for (let r = 0; r < BOYUT; r++) for (let c = 0; c < BOYUT; c++) if (isaret[r][c]) sonuc.push([r, c]);
  return sonuc;
}

const icinde = ([r, c]) => r >= 0 && r < BOYUT && c >= 0 && c < BOYUT;

export function takasGecerliMi(tahta, a, b) {
  if (!icinde(a) || !icinde(b)) return false;
  if (Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) !== 1) return false;
  if (tahta[a[0]][a[1]] === tahta[b[0]][b[1]]) return false;
  const t = kopya(tahta);
  [t[a[0]][a[1]], t[b[0]][b[1]]] = [t[b[0]][b[1]], t[a[0]][a[1]]];
  return eslesmeleriBul(t).length > 0;
}

export function hamleVarMi(tahta) {
  for (let r = 0; r < BOYUT; r++) {
    for (let c = 0; c < BOYUT; c++) {
      if (c + 1 < BOYUT && takasGecerliMi(tahta, [r, c], [r, c + 1])) return true;
      if (r + 1 < BOYUT && takasGecerliMi(tahta, [r, c], [r + 1, c])) return true;
    }
  }
  return false;
}

export function yeniTahta(rastgele = Math.random) {
  for (;;) {
    const t = Array.from({ length: BOYUT }, () => new Array(BOYUT).fill(0));
    for (let r = 0; r < BOYUT; r++) {
      for (let c = 0; c < BOYUT; c++) {
        // Soldaki iki ya da üstteki iki taşla üçlü kuracak türü seçme
        const yasak = new Set();
        if (c >= 2 && t[r][c - 1] === t[r][c - 2]) yasak.add(t[r][c - 1]);
        if (r >= 2 && t[r - 1][c] === t[r - 2][c]) yasak.add(t[r - 1][c]);
        const izinli = [];
        for (let k = 0; k < TUR_SAYISI; k++) if (!yasak.has(k)) izinli.push(k);
        t[r][c] = izinli[Math.floor(rastgele() * izinli.length) % izinli.length];
      }
    }
    if (hamleVarMi(t)) return t;
  }
}

// Tek patlama adımı: eşleşenleri patlat, düşür, üstten doldur.
// Eşleşme yoksa null. dusus[r][c]: (r,c)'deki taşın kaç satır düştüğü (yeni taşlar tahtanın üstünden gelir).
export function birAdim(tahta, zincir, rastgele = Math.random) {
  const patlayan = eslesmeleriBul(tahta);
  if (patlayan.length === 0) return null;
  const t = kopya(tahta);
  for (const [r, c] of patlayan) t[r][c] = -1;
  const dusus = Array.from({ length: BOYUT }, () => new Array(BOYUT).fill(0));
  for (let c = 0; c < BOYUT; c++) {
    let yaz = BOYUT - 1;
    for (let r = BOYUT - 1; r >= 0; r--) {
      if (t[r][c] < 0) continue;
      t[yaz][c] = t[r][c];
      dusus[yaz][c] = yaz - r;
      yaz--;
    }
    const bos = yaz + 1;
    for (let r = yaz; r >= 0; r--) {
      t[r][c] = rastgeleTur(rastgele);
      dusus[r][c] = bos;
    }
  }
  return { tahta: t, patlayan, dusus, puan: patlayan.length * 10 * zincir };
}

export function coz(tahta, rastgele = Math.random) {
  let t = kopya(tahta), puan = 0, zincir = 0;
  for (;;) {
    const a = birAdim(t, zincir + 1, rastgele);
    if (!a) break;
    zincir++;
    puan += a.puan;
    t = a.tahta;
  }
  return { tahta: t, puan, zincir };
}
