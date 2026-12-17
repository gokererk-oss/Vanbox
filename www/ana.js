(function () {
  'use strict';
  var DIL = { tur: 'Türkçe', eng: 'İngilizce', deu: 'Almanca', fra: 'Fransızca',
              ara: 'Arapça', rus: 'Rusça', spa: 'İspanyolca', mul: 'Çok dilli' };
  // Bilgi hızlı kartları: öneklerin sırası önceliktir; ilk yüklü kitap kullanılır.
  var HIZLI = {
    'vikipedi': ['wikipedia_tr_all'],
    'ifixit': ['ifixit_tr_all'],
    'afet': ['zimgit-post-disaster_en', 'ready.gov_en_all'],
    'ilk-yardim': ['wikipedia_en_medicine', 'mdwiki_en_all']
  };
  var BILINMIYOR = 'bilinmiyor';

  function $(id) { return document.getElementById(id); }
  function bos(el) { while (el.firstChild) el.removeChild(el.firstChild); }
  function sayi(n, en_az, en_cok) {
    return n.toLocaleString('tr-TR', { minimumFractionDigits: en_az, maximumFractionDigits: en_cok });
  }
  function boyut(b) {
    if (b >= 1e12) return sayi(b / 1e12, 1, 1) + ' TB';
    return sayi(Math.round(b / 1e9), 0, 0) + ' GB';
  }
  function degerYaz(id, metin) { $(id).querySelector('strong').textContent = metin; }

  function uyarilariCiz(d) {
    var liste = Array.isArray(d.uyarilar) ? d.uyarilar : [];
    var kap = $('uyari-listesi');
    bos(kap);
    liste.forEach(function (u) {
      var p = document.createElement('p');
      p.textContent = String(u);
      kap.appendChild(p);
    });
    $('uyarilar').hidden = liste.length === 0;
  }

  function kitapBul(kitaplar, onekler) {
    for (var i = 0; i < onekler.length; i++) {
      for (var j = 0; j < kitaplar.length; j++) {
        var k = kitaplar[j];
        if (k && typeof k.ad === 'string' && k.ad.indexOf(onekler[i]) === 0 &&
            typeof k.url === 'string' && k.url.indexOf('/wiki/') === 0) return k;
      }
    }
    return null;
  }

  // Harita kartı yalnız harita indirildiyse (durum.json "harita.var").
  function haritaCiz(d) {
    var kart = document.querySelector('#kitaplar [data-kart="harita"]');
    var var_ = !!(d && d.harita && typeof d.harita === 'object' && d.harita.var === true);
    if (var_) kart.setAttribute('href', '/harita/');
    else kart.removeAttribute('href');
    kart.hidden = !var_;
  }

  // Mobilde (2 sütun) tek kalan kart iki sütunu kaplar; masaüstünde kartlar ve
  // "Tüm arşivler" tek satıra sığsın diye sütun sayısı en az 5, gerekirse fazlası.
  function bilgiDuzeni() {
    var kap = $('kitaplar');
    var kartlar = kap.querySelectorAll('[data-kart]');
    var gorunen = [];
    for (var i = 0; i < kartlar.length; i++) {
      kartlar[i].classList.remove('tek');
      if (!kartlar[i].hidden) gorunen.push(kartlar[i]);
    }
    if (gorunen.length % 2 === 1) gorunen[gorunen.length - 1].classList.add('tek');
    kap.style.setProperty('--sutun', String(Math.max(5, gorunen.length + 1)));
  }

  // Durum yoksa (yükleniyor ya da alınamadı) yalnız "Tüm arşivler" görünür.
  function kitaplariCiz(d) {
    var kitaplar = d && Array.isArray(d.kitaplar) ? d.kitaplar : [];
    haritaCiz(d);
    var kartlar = document.querySelectorAll('#kitaplar [data-kart]:not([data-kart="harita"])');
    for (var i = 0; i < kartlar.length; i++) {
      var kart = kartlar[i];
      var k = kitapBul(kitaplar, HIZLI[kart.getAttribute('data-kart')] || []);
      if (!k) {
        kart.hidden = true;
        kart.removeAttribute('href');
        continue;
      }
      kart.setAttribute('href', k.url);
      var alt = kart.querySelector('small');
      var dil = k.dil && k.dil !== 'tur' ? (DIL[k.dil] || String(k.dil)) : '';
      alt.textContent = dil;
      alt.hidden = !dil;
      kart.hidden = false;
    }
    bilgiDuzeni();
  }

  function videoCiz(v) {
    var kutu = $('durum-video');
    var ek = kutu.querySelector('.ek');
    v = v && typeof v === 'object' ? v : null;
    var isleniyor = v && typeof v.isleniyor === 'string' ? v.isleniyor : '';
    var bekleyen = v && typeof v.bekleyen === 'number' ? v.bekleyen : null;
    var metin;
    if (bekleyen > 0) metin = bekleyen + ' video hazırlanıyor';
    else if (isleniyor) metin = '1 video hazırlanıyor';
    else if (bekleyen === 0) metin = 'Hazırlanan video yok';
    else metin = BILINMIYOR;
    if (v && v.uzun_suren === true) metin += ' (uzun sürebilir)';
    degerYaz('durum-video', metin);
    ek.textContent = isleniyor || 'Videolar';
    ek.title = isleniyor;
    kutu.querySelector('.voltaj').hidden = !(v && v.duraklatildi_voltaj === true);
  }

  function durumuCiz(d) {
    var disk = d.disk && typeof d.disk === 'object' ? d.disk : null;
    degerYaz('durum-disk', disk && disk.bagli === false ? 'Disk bulunamadı'
      : disk && typeof disk.bos === 'number' ? boyut(disk.bos) + ' boş' : BILINMIYOR);
    degerYaz('durum-sicaklik', typeof d.sicaklik === 'number'
      ? sayi(d.sicaklik, 0, 1) + ' °C' : BILINMIYOR);
    videoCiz(d.video);
    degerYaz('durum-guncelleme', typeof d.zaman === 'number'
      ? new Date(d.zaman * 1000).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit', hour12: false })
      : BILINMIYOR);
    if (typeof d.wifi_adi === 'string' && d.wifi_adi) $('wifi-adi').textContent = d.wifi_adi;
    $('durum-degerler').hidden = false;
    $('durum-hata').hidden = true;
  }

  function yukle() {
    fetch('/durum.json', { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        if (!d || typeof d !== 'object') throw new Error('biçim');
        uyarilariCiz(d); kitaplariCiz(d); durumuCiz(d);
      })
      .catch(function () {
        kitaplariCiz(null);
        $('durum-degerler').hidden = true;
        $('durum-hata').hidden = false;
      });
  }
  kitaplariCiz(null);
  yukle();
  setInterval(yukle, 60000);
})();
