import test from 'node:test';
import assert from 'node:assert/strict';
import { bulmacaUret, cozumSayisi, hataliHucreler } from '../../www/oyunlar/sudoku-mantik.js';
import {
  yeniTahta, eslesmeleriBul, takasGecerliMi, coz, hamleVarMi,
} from '../../www/oyunlar/uclu-mantik.js';
import { KELIMELER } from '../../www/oyunlar/kelimeler.js';

// Küçük tohumlu sözde rastgele üreteç (mulberry32)
function tohumlu(tohum) {
  let a = tohum >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---------- Sudoku ----------

function gecerliCozum(t) {
  const birimler = [];
  for (let i = 0; i < 9; i++) {
    birimler.push([...Array(9).keys()].map(j => i * 9 + j));            // satır
    birimler.push([...Array(9).keys()].map(j => j * 9 + i));            // sütun
    const r0 = Math.floor(i / 3) * 3, c0 = (i % 3) * 3;
    birimler.push([...Array(9).keys()].map(j => (r0 + Math.floor(j / 3)) * 9 + c0 + (j % 3)));
  }
  return birimler.every(b => b.map(k => t[k]).sort().join('') === '123456789');
}

const ARALIK = { kolay: [40, 45], orta: [32, 36], zor: [26, 30] };

for (const [zorluk, [enAz, enCok]] of Object.entries(ARALIK)) {
  test(`sudoku ${zorluk}: tek çözüm, ipucu ${enAz}–${enCok}, geçerli çözüm`, () => {
    const r = tohumlu(zorluk.length * 1000 + 7);
    for (let n = 0; n < 5; n++) {
      const { bulmaca, cozum } = bulmacaUret(zorluk, r);
      assert.equal(bulmaca.length, 81);
      assert.equal(cozum.length, 81);
      const ipucu = bulmaca.filter(v => v !== 0).length;
      assert.ok(ipucu >= enAz && ipucu <= enCok, `ipucu ${ipucu}`);
      assert.equal(cozumSayisi(bulmaca), 1);
      assert.ok(gecerliCozum(cozum));
      bulmaca.forEach((v, i) => { if (v) assert.equal(v, cozum[i]); });
    }
  });
}

test('sudoku zor bulmaca hızlı üretilir', () => {
  const r = tohumlu(42);
  const bas = performance.now();
  for (let n = 0; n < 5; n++) bulmacaUret('zor', r);
  assert.ok((performance.now() - bas) / 5 < 1000);
});

test('cozumSayisi: boş, çözülmüş ve çelişkili tahta', () => {
  const { cozum } = bulmacaUret('kolay', tohumlu(1));
  assert.equal(cozumSayisi(new Array(81).fill(0)), 2);
  assert.equal(cozumSayisi(new Array(81).fill(0), 5), 5);
  assert.equal(cozumSayisi(cozum), 1);
  const celiski = new Array(81).fill(0);
  celiski[0] = 5; celiski[8] = 5;
  assert.equal(cozumSayisi(celiski), 0);
});

test('hataliHucreler satır, sütun ve kutu çakışmasını bulur', () => {
  const bos = new Array(81).fill(0);
  assert.deepEqual([...hataliHucreler(bos)], []);

  const satir = bos.slice(); satir[0] = 5; satir[8] = 5;
  assert.deepEqual([...hataliHucreler(satir)].sort((a, b) => a - b), [0, 8]);

  const sutun = bos.slice(); sutun[4] = 7; sutun[76] = 7;
  assert.deepEqual([...hataliHucreler(sutun)].sort((a, b) => a - b), [4, 76]);

  const kutu = bos.slice(); kutu[30] = 2; kutu[50] = 2;          // (3,3) ve (5,5)
  assert.deepEqual([...hataliHucreler(kutu)].sort((a, b) => a - b), [30, 50]);

  const farkli = bos.slice(); farkli[0] = 1; farkli[80] = 1;      // aynı birimde değil
  assert.equal(hataliHucreler(farkli).size, 0);

  const { cozum } = bulmacaUret('kolay', tohumlu(3));
  assert.equal(hataliHucreler(cozum).size, 0);
});

// ---------- Üçle Patlat ----------

// (2r + c) % 6: satırda aynı tür 6, sütunda 3 aralıkla tekrar eder →
// hazır eşleşme yok ve tek takasla eşleşme kurulamaz.
function desen() {
  return Array.from({ length: 8 }, (_, r) => Array.from({ length: 8 }, (_, c) => (2 * r + c) % 6));
}

test('yeniTahta: 8×8, hazır eşleşme yok, hamle var (50 kez)', () => {
  const r = tohumlu(9);
  for (let n = 0; n < 50; n++) {
    const t = yeniTahta(r);
    assert.equal(t.length, 8);
    for (const satir of t) {
      assert.equal(satir.length, 8);
      for (const v of satir) assert.ok(Number.isInteger(v) && v >= 0 && v < 6);
    }
    assert.deepEqual(eslesmeleriBul(t), []);
    assert.equal(hamleVarMi(t), true);
  }
});

test('eslesmeleriBul bilinen tahtada doğru koordinatlar', () => {
  const t = desen();
  assert.deepEqual(eslesmeleriBul(t), []);
  t[2][1] = t[2][2] = t[2][3] = 0;                     // yatay 3
  t[4][6] = t[5][6] = t[6][6] = t[7][6] = 5;           // dikey 4
  assert.deepEqual(eslesmeleriBul(t), [[2, 1], [2, 2], [2, 3], [4, 6], [5, 6], [6, 6], [7, 6]]);
});

test('eslesmeleriBul kesişen yatay ve dikey eşleşmede hücreyi bir kez verir', () => {
  const t = desen();
  t[3][2] = t[3][3] = t[3][4] = 4;
  t[2][3] = t[4][3] = 4;
  const m = eslesmeleriBul(t);
  assert.deepEqual(m, [[2, 3], [3, 2], [3, 3], [3, 4], [4, 3]]);
});

test('takasGecerliMi', () => {
  const t = desen();
  t[0][0] = 3; t[0][1] = 3; t[1][2] = 3;               // [0][2]↔[1][2] → 3,3,3,3
  assert.deepEqual(eslesmeleriBul(t), []);
  assert.equal(takasGecerliMi(t, [0, 2], [1, 2]), true);
  assert.equal(takasGecerliMi(t, [1, 2], [0, 2]), true);
  assert.equal(takasGecerliMi(t, [0, 2], [2, 2]), false); // komşu değil
  assert.equal(takasGecerliMi(t, [0, 1], [1, 2]), false); // çapraz
  assert.equal(takasGecerliMi(t, [5, 5], [5, 6]), false); // eşleşme yok
  assert.equal(takasGecerliMi(t, [0, 7], [0, 8]), false); // tahta dışı
  assert.equal(t[0][2], 2, 'tahta değişmemeli');
});

test('hamleVarMi: hamlesiz tahtada false', () => {
  assert.equal(hamleVarMi(desen()), false);
});

test('coz: eşleşme yoksa tahta aynı, puan 0', () => {
  const t = desen();
  const s = coz(t, tohumlu(1));
  assert.deepEqual(s.tahta, desen());
  assert.equal(s.puan, 0);
  assert.equal(s.zincir, 0);
});

test('coz: patlat, düşür, doldur; zincir puanı', () => {
  const t = desen();
  // 7. satır: 0..2 sütunları patlar; 6. satırdan inen 1 ve 2. sütundaki 4'ler
  // 7. satır 3. sütundaki 4 ile ikinci (zincir) eşleşmeyi kurar.
  t[7][0] = t[7][1] = t[7][2] = 1;
  t[6][1] = t[6][2] = 4; t[7][3] = 4;
  assert.deepEqual(eslesmeleriBul(t), [[7, 0], [7, 1], [7, 2]]);
  // Doldurma sırası sabit: 0, 2, 4, 1, 3, 5, ... (eşleşme kurmayacak biçimde)
  const sira = [0, 2, 4, 1, 3, 5];
  let i = 0;
  const r = () => (sira[i++ % sira.length] + 0.5) / 6;
  const s = coz(t, r);
  assert.equal(s.zincir, 2);
  assert.equal(s.puan, 3 * 10 * 1 + 3 * 10 * 2);
  assert.deepEqual(eslesmeleriBul(s.tahta), []);
  for (const satir of s.tahta) for (const v of satir) assert.ok(Number.isInteger(v) && v >= 0 && v < 6);
  assert.equal(t[7][0], 1, 'girdi tahtası değişmemeli');
});

// ---------- Adam Asmaca kelimeleri ----------

test('kelimeler: en az 150, büyük harf Türk alfabesi, tekrarsız', () => {
  assert.ok(KELIMELER.length >= 150, `${KELIMELER.length}`);
  for (const k of KELIMELER) assert.match(k, /^[ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ]{3,10}$/u, k);
  assert.equal(new Set(KELIMELER).size, KELIMELER.length);
});
