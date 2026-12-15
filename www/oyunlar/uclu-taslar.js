// Üçle Patlat kamp taşları. Eşleme tasarım kitindeki game/tiles.json'dan
// (tasarim/VanBox_Kit/game/tiles.json) alınmıştır; sıra, oyun mantığındaki
// taş türüdür (0–5). Kimlikler sabittir; testler kitle aynı olduğunu denetler.
export const TASLAR = Object.freeze([
  { id: 'tent', ad: 'Çadır', svg: 'tent.svg', mono: 'tent-mono.svg' },
  { id: 'pine', ad: 'Çam ağacı', svg: 'pine.svg', mono: 'pine-mono.svg' },
  { id: 'fire', ad: 'Kamp ateşi', svg: 'fire.svg', mono: 'fire-mono.svg' },
  { id: 'lantern', ad: 'Fener', svg: 'lantern.svg', mono: 'lantern-mono.svg' },
  { id: 'backpack', ad: 'Sırt çantası', svg: 'backpack.svg', mono: 'backpack-mono.svg' },
  { id: 'compass', ad: 'Pusula', svg: 'compass.svg', mono: 'compass-mono.svg' },
]);

export const TAS_KLASORU = '/oyunlar/taslar/';
