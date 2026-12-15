(function () {
  'use strict';
  var DIL = { tur: 'Türkçe', eng: 'İngilizce', deu: 'Almanca', fra: 'Fransızca',
              ara: 'Arapça', rus: 'Rusça', spa: 'İspanyolca', mul: 'Çok dilli' };

  function $(id) { return document.getElementById(id); }
  function bos(el) { while (el.firstChild) el.removeChild(el.firstChild); }
  function sayi(n, basamak) {
    return n.toLocaleString('tr-TR', { minimumFractionDigits: basamak, maximumFractionDigits: basamak });
  }
  function boyut(b) {
    if (b >= 1e12) return sayi(b / 1e12, 1) + ' TB';
    return sayi(Math.round(b / 1e9), 0) + ' GB';
  }
  function satir(liste, metin, alt) {
    var li = document.createElement('li');
    li.textContent = metin;
    if (alt) {
      var k = document.createElement('small');
      k.textContent = alt;
      li.appendChild(k);
    }
    liste.appendChild(li);
  }

  function uyarilariCiz(d) {
    var kutu = $('uyarilar');
    bos(kutu);
    var liste = Array.isArray(d.uyarilar) ? d.uyarilar : [];
    liste.forEach(function (u) {
      var p = document.createElement('p');
      p.textContent = u;
      kutu.appendChild(p);
    });
    kutu.hidden = liste.length === 0;
  }

  function kitaplariCiz(d) {
    var kutu = $('kitaplar');
    if (!Array.isArray(d.kitaplar)) return;
    bos(kutu);
    d.kitaplar.forEach(function (k) {
      var a = document.createElement('a');
      a.className = 'kart';
      a.href = k.url;
      var b = document.createElement('strong');
      b.textContent = k.baslik || k.ad;
      a.appendChild(b);
      if (k.dil) {
        var s = document.createElement('span');
        s.textContent = DIL[k.dil] || k.dil;
        a.appendChild(s);
      }
      kutu.appendChild(a);
    });
  }

  function durumuCiz(d) {
    var l = $('durum-satirlari');
    bos(l);
    if (d.disk && d.disk.bagli === false) satir(l, 'Disk bulunamadı');
    else if (d.disk && typeof d.disk.bos === 'number') satir(l, boyut(d.disk.bos) + ' boş');
    if (typeof d.sicaklik === 'number') satir(l, 'Sıcaklık: ' + sayi(d.sicaklik, 1) + ' °C');
    var v = d.video;
    if (v && v.bekleyen > 0) satir(l, v.bekleyen + ' video hazırlanıyor', v.isleniyor || null);
    else if (v && v.isleniyor) satir(l, '1 video hazırlanıyor', v.isleniyor);
    if (v && v.duraklatildi_voltaj) satir(l, 'Video hazırlama bekliyor (düşük voltaj)');
    if (d.wifi_adi) $('wifi-adi').textContent = d.wifi_adi;
    var g = $('durum-guncelleme');
    if (typeof d.zaman === 'number') {
      g.textContent = 'Güncellendi: ' + new Date(d.zaman * 1000)
        .toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit', hour12: false });
      g.hidden = false;
    } else {
      g.hidden = true;
    }
    $('durum-hata').hidden = true;
  }

  function yukle() {
    fetch('/durum.json', { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { uyarilariCiz(d); kitaplariCiz(d); durumuCiz(d); })
      .catch(function () {
        bos($('durum-satirlari'));
        $('durum-guncelleme').hidden = true;
        $('durum-hata').hidden = false;
      });
  }
  yukle();
  setInterval(yukle, 60000);
})();
