/* VanBox tema düğmesi. Seçim localStorage 'vanbox:tema' ('acik' | 'koyu') ve
   <html data-tema>; seçim yoksa sistem teması izlenir. İlk boyamadan önceki
   uygulama, her sayfanın <head> içindeki küçük satır içi betiktedir. */
(function () {
  'use strict';
  var ANAHTAR = 'vanbox:tema';
  var kok = document.documentElement;
  var sistem = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var dugme = document.getElementById('tema-dugmesi');

  function etkin() {
    return kok.getAttribute('data-tema') || (sistem && sistem.matches ? 'koyu' : 'acik');
  }
  function etiketle() {
    if (!dugme) return;
    var ad = etkin() === 'koyu' ? 'Açık tema' : 'Koyu tema';
    dugme.setAttribute('aria-label', ad);
    dugme.title = ad;
  }

  if (dugme) {
    dugme.addEventListener('click', function () {
      var yeni = etkin() === 'koyu' ? 'acik' : 'koyu';
      kok.setAttribute('data-tema', yeni);
      try { localStorage.setItem(ANAHTAR, yeni); } catch (e) { /* depolama kapalı */ }
      etiketle();
    });
  }
  if (sistem && sistem.addEventListener) sistem.addEventListener('change', etiketle);
  etiketle();
})();
