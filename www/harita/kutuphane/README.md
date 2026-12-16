# Harita kütüphaneleri (gömülü, sabit sürüm)

`/harita/` sayfası internetsiz çalışsın diye bu dosyalar depoya kopyalandı.
Dosyalar npm paketlerinden **değiştirilmeden** alındı (2026-12-16).

| Paket | Sürüm | Lisans | Dosyalar |
|---|---|---|---|
| maplibre-gl | 6.22.0 | BSD-3-Clause (`LICENSE-maplibre-gl.txt`) | `maplibre-gl.mjs`, `maplibre-gl-worker.mjs`, `maplibre-gl.css` |
| pmtiles | 4.5.0 | BSD-3-Clause (`LICENSE-pmtiles.txt`); içinde gömülü fflate, MIT (`LICENSE-fflate.txt`) | `pmtiles.js` (`dist/pmtiles.js`, `window.pmtiles`) |
| @protomaps/basemaps | 5.7.2 | BSD-3-Clause, görsel tasarım CC0 (`LICENSE-basemaps.md`) | `basemaps.js` (`dist/basemaps.js`, `window.basemaps`) |

Özet: maplibre-gl 6.22.0, pmtiles 4.5.0, @protomaps/basemaps 5.7.2.

Kaynak: `https://registry.npmjs.org/<paket>/-/<ad>-<sürüm>.tgz`.

SHA-256:

```
69aabd76b8f12c0ea23ad7baa1aa2450bf03779260c27cec184c17db25468dbc  maplibre-gl.mjs
14531afed0d916ee11ae33d6be255a0ed815e705f4215cf7bf742c871290f850  maplibre-gl-worker.mjs
6ab12996c35314b14b2d5fdb0a151bc40c20a94a3b8ef02128c8e82202ce6cf2  maplibre-gl.css
caf981bc46f6327ee7e65d5dc964d89d38a69f60edca2bd4c5c890c21b554c6c  pmtiles.js
551864f01da1bfe3005e99987197f22f56d0c35f9a10fa1727a889e2434af16d  basemaps.js
```

## Yazı tipleri ve simgeler

`../yazitipleri/` ve `../simgeler/`, `github.com/protomaps/basemaps-assets`
deposundan (commit `028c18f713baecad011301ff7a69acc39bcc2ae7`) alındı:

- Yazı tipleri: `Noto Sans Regular`, `Noto Sans Medium`, `Noto Sans Italic`
  (stilin kullandığı üç yazı tipi), SIL Open Font License 1.1 (`../yazitipleri/OFL.txt`).
  Aralıklar: 0-255, 256-511, 512-767 (Latin, Türkçe harfler), 768-1023 (Yunan),
  1024-1279 (Kiril), 1280-1535 (Ermeni), 4096-4351 (Gürcü), 7680-7935 (genişletilmiş
  Latin), 8192-8447 (noktalama). Türkiye kutusundaki komşu ülke adları da bunları ister.
- Simgeler: `sprites/v4` light/dark (1x, 2x); tangrams/icons'tan türetilmiş, MIT
  (`../simgeler/LICENSE.md`).

## Güncelleme

Sürüm değiştirirken üç paketi birlikte güncelleyin; basemaps stilinin v4 karo
şemasıyla uyumlu olması gerekir (`kutu/harita.py` yalnız 4.x yapımlarını indirir).
`node --test tests/web/harita.test.mjs` haritayı gerçekten çizerek doğrular.
