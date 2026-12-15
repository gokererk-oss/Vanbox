// Sudoku mantığı (DOM'a dokunmaz; tarayıcıda ve Node'da çalışır).
// Tahta: 81 elemanlı dizi, satır satır; boş hücre = 0.

const ARALIK = { kolay: [40, 45], orta: [32, 36], zor: [26, 30] };
const TUM = 0x3fe; // 1..9 rakamlarının bitleri

const SATIR = [], SUTUN = [], KUTU = [];
for (let i = 0; i < 81; i++) {
  SATIR.push(Math.floor(i / 9));
  SUTUN.push(i % 9);
  KUTU.push(Math.floor(i / 27) * 3 + Math.floor((i % 9) / 3));
}

// Her satır, sütun ve 3×3 kutunun hücre indeksleri (27 birim)
const BIRIMLER = [];
for (let k = 0; k < 9; k++) {
  BIRIMLER.push([], [], []);
}
for (let i = 0; i < 81; i++) {
  BIRIMLER[SATIR[i] * 3].push(i);
  BIRIMLER[SUTUN[i] * 3 + 1].push(i);
  BIRIMLER[KUTU[i] * 3 + 2].push(i);
}

function bitSay(m) {
  let n = 0;
  while (m) { m &= m - 1; n++; }
  return n;
}

function karistir(dizi, rastgele) {
  for (let i = dizi.length - 1; i > 0; i--) {
    const j = Math.floor(rastgele() * (i + 1));
    [dizi[i], dizi[j]] = [dizi[j], dizi[i]];
  }
  return dizi;
}

// Geri izlemeli arama. ziyaret(t) her tam çözümde çağrılır; true dönerse arama durur.
// Rakam sırası rastgele ise rastgele bir tam tahta da üretir.
function ara(tahta, ziyaret, rastgele) {
  const t = tahta.slice();
  const sat = new Array(9).fill(0), sut = new Array(9).fill(0), kut = new Array(9).fill(0);
  for (let i = 0; i < 81; i++) {
    const v = t[i];
    if (!v) continue;
    const bit = 1 << v;
    if ((sat[SATIR[i]] | sut[SUTUN[i]] | kut[KUTU[i]]) & bit) return; // çelişkili tahta
    sat[SATIR[i]] |= bit; sut[SUTUN[i]] |= bit; kut[KUTU[i]] |= bit;
  }

  function adim() {
    // En az adayı olan boş hücreyi seç
    let secilen = -1, secilenMaske = 0, enAz = 10;
    for (let i = 0; i < 81; i++) {
      if (t[i]) continue;
      const m = TUM & ~(sat[SATIR[i]] | sut[SUTUN[i]] | kut[KUTU[i]]);
      const n = bitSay(m);
      if (n === 0) return false;
      if (n < enAz) { enAz = n; secilen = i; secilenMaske = m; if (n === 1) break; }
    }
    if (secilen < 0) return ziyaret(t);
    const adaylar = [];
    for (let v = 1; v <= 9; v++) if (secilenMaske & (1 << v)) adaylar.push(v);
    if (rastgele) karistir(adaylar, rastgele);
    const r = SATIR[secilen], c = SUTUN[secilen], k = KUTU[secilen];
    for (const v of adaylar) {
      const bit = 1 << v;
      t[secilen] = v; sat[r] |= bit; sut[c] |= bit; kut[k] |= bit;
      const dur = adim();
      t[secilen] = 0; sat[r] &= ~bit; sut[c] &= ~bit; kut[k] &= ~bit;
      if (dur) return true;
    }
    return false;
  }
  adim();
}

export function cozumSayisi(tahta, sinir = 2) {
  let sayi = 0;
  ara(tahta, () => ++sayi >= sinir);
  return sayi;
}

function tamTahta(rastgele) {
  let sonuc = null;
  ara(new Array(81).fill(0), t => { sonuc = t.slice(); return true; }, rastgele);
  return sonuc;
}

export function bulmacaUret(zorluk, rastgele = Math.random) {
  const aralik = ARALIK[zorluk];
  if (!aralik) throw new Error('Bilinmeyen zorluk: ' + zorluk);
  const [enAz, enCok] = aralik;
  for (let deneme = 0; deneme < 50; deneme++) {
    const cozum = tamTahta(rastgele);
    const hedef = enAz + Math.floor(rastgele() * (enCok - enAz + 1));
    const bulmaca = cozum.slice();
    let ipucu = 81;
    const sira = karistir([...Array(81).keys()], rastgele);
    for (const i of sira) {
      if (ipucu <= hedef) break;
      bulmaca[i] = 0;
      if (cozumSayisi(bulmaca, 2) === 1) ipucu--;
      else bulmaca[i] = cozum[i];
    }
    if (ipucu <= enCok) return { bulmaca, cozum };
  }
  throw new Error('Bulmaca üretilemedi');
}

export function hataliHucreler(tahta) {
  const hatali = new Set();
  for (const birim of BIRIMLER) {
    const gorulen = new Map();
    for (const i of birim) {
      const v = tahta[i];
      if (!v) continue;
      if (gorulen.has(v)) { hatali.add(i); hatali.add(gorulen.get(v)); }
      else gorulen.set(v, i);
    }
  }
  return hatali;
}
