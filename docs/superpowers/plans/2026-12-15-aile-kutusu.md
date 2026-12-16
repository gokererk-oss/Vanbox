# Aile Kutusu Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Raspberry Pi 5'i; kendi Wi-Fi ağını yayınlayan, Kiwix ile çevrimdışı Vikipedi ve Jellyfin ile film/dizi sunan, tek betikle kurulan bir "Aile Kutusu"na çeviren depo.

**Architecture:** Mantık Python 3 standart kütüphanesiyle `kutu/` paketinde (içerik indirici, video hazırlayıcı, durum toplayıcı, Jellyfin kurulum istemcisi); her biri `python3 -m kutu.<modul>` ile çalışır ve systemd zamanlayıcılarıyla tetiklenir. Sistem yapılandırması (`sistem/`) statik dosyalardır, `kur.sh` bunları yerine koyar. Ana sayfa (`www/`) yalnızca `/durum.json` okuyan statik HTML/JS'tir.

**Tech Stack:** Raspberry Pi OS Lite 64-bit (Debian 13 / Python 3.13), bash, NetworkManager, nginx, kiwix-tools, Jellyfin (resmi Debian deposu), Samba, ffmpeg/ffprobe, systemd. Testler: pytest, Node 22 + Playwright (konteynerde kurulu), shellcheck, `nginx -t`, `testparm`.

**Spec:** `docs/2026-12-15-aile-kutusu-tasarim.md`

## Global Constraints

- Pi üzerinde Python yalnızca standart kütüphane; `pip` bağımlılığı yok. Testler konteynerde pytest ile.
- Kullanıcıya görünen her metin (betik çıktıları, sorular, uyarılar, web sayfası) Türkçe.
- Web sayfalarında dış kaynak (CDN, web fontu, harici betik) yok.
- Yollar: içerik kökü `/srv/kutu` (`zim/`, `filmler/`, `diziler/`, `jellyfin/`); kurulum `/opt/aile-kutusu`; ayarlar `/etc/aile-kutusu/ayarlar.conf`; çalışma dosyaları `/run/aile-kutusu/`; kalıcı video durumu `/srv/kutu/.video-durum.json`.
- Ağ: hotspot IP `10.42.0.1/24`, kısa ad `kutu.lan`, varsayılan SSID `VanBox` (Task 11; önceden `AileKutusu`), ülke `TR`, bant `a` kanal `36` (alternatif `bg` kanal `6`), WPA2-PSK, şifre ≥ 8 karakter.
- Servisler: kiwix-serve `127.0.0.1:8080` kök `/wiki`; Jellyfin `8096`, Base URL `/jellyfin`; nginx `:80` hepsinin önünde.
- Doğrudan oynatma kuralı: video H.264 **ve** piksel biçimi `yuv420p`/`yuvj420p` **ve** yükseklik ≤ 1088 → dokunma. Aksi halde: `libx264 -preset veryfast -crf 21 -pix_fmt yuv420p -profile:v high`, yükseklik > 1080 ise `scale=-2:1080`, ses ve altyazı kopyalanır (`mov_text` → `srt`), çıktı `.mkv`.
- Video işi: aynı anda tek dönüştürme, `Nice=15`, `IOSchedulingClass=idle`, `CPUQuota=300%`; düşük voltajda (`vcgencmd get_throttled` bit 0) duraklar.
- Jellyfin kullanıcı politikası: `EnableVideoPlaybackTranscoding=false`, `EnableAudioPlaybackTranscoding=true`, `EnablePlaybackRemuxing=true`. Aile profilleri + `Misafir` şifresiz; yönetici şifreli.
- Betikler tekrar çalıştırılabilir (idempotent). SSD biçimlendirme yalnızca kullanıcı `EVET` yazınca.
- journald: `Storage=volatile`.
- HAS_Disk'ten (MIT, © 2026 Burak Bozkurt) uyarlanan dosyalar `NOTICE` dosyasında ve dosya başlığında belirtilir.

## Review Focus

1. **Türkçe karakter, boşluk, tırnak içeren dosya adları** (`Esaretin Bedeli (1994) – "Özel".mkv`) → video hazırlayıcı ve durum sorunsuz işler (kabuk yok, argüman listesi). Test: Task 3 `test_turkce_ve_ozel_karakterli_ad`.
2. **Samba ile kopyalanması sürmekte olan dosya** → boyutu iki tarama arasında sabitlenip 60 sn eskiyene kadar işlenmez. Test: Task 4 `test_kopyalanan_dosya_beklenir`.
3. **İlk video akışı kapak resmi (attached_pic) olan dosya** → gerçek video akışı seçilir. Test: Task 3 `test_kapak_resmi_atlanir`.
4. **SSD takılı/bağlı değil** → hiçbir modül SD karta `/srv/kutu` altında klasör/dosya oluşturmaz; durum "Disk bulunamadı" uyarısı verir. Test: Task 2 `test_disk_bagli_degilse_durur`, Task 4 `test_disk_bagli_degilse_tarama_yok`, Task 5 `test_disk_yok_uyarisi`.
5. **Dönüştürme yarıda kalır / bozuk dosya** → orijinal sağlam, geçici dosya silinmiş, durum `hata`, dosya değişmedikçe tekrar denenmez. Test: Task 4 `test_bozuk_dosya_hata_ve_tekrar_yok`.

---

## Dosya Yapısı

```
aile-kutusu/
├── kur.sh                      # Ana kurulum (Task 9)
├── ssd-hazirla.sh              # SSD biçimlendirme + fstab (Task 9)
├── icerik-indir.sh             # python3 -m kutu.icerik sarmalayıcı (Task 2)
├── durum.sh                    # python3 -m kutu.durum metin sarmalayıcı (Task 5)
├── NOTICE                      # HAS_Disk MIT bildirimi (Task 2)
├── config/icerik.conf          # ZIM listesi (Task 2)
├── kutu/
│   ├── __init__.py
│   ├── ayarlar.py              # Task 1
│   ├── icerik.py               # Task 2
│   ├── video.py                # Task 3–4
│   ├── durum.py                # Task 5
│   └── jellyfin.py             # Task 6
├── www/index.html, stil.css, ana.js          # Task 7
├── sistem/
│   ├── nginx/aile-kutusu.conf                # Task 8
│   ├── samba/aile-kutusu.conf                # Task 8
│   ├── dnsmasq/kutu.conf                     # Task 8
│   ├── journald/kutu.conf                    # Task 8
│   └── systemd/ kiwix.service, kutu-video.{service,timer},
│       kutu-durum.{service,timer}, jellyfin.service.d/kutu.conf   # Task 8
├── tests/                      # pytest + web testleri
└── docs/ README.md (kök), docs/kullanim.md   # Task 10
```

---

### Task 1: Proje iskeleti ve ayarlar

**Files:**
- Create: `kutu/__init__.py`, `kutu/ayarlar.py`, `pyproject.toml` (yalnız pytest ayarı: `testpaths = ["tests"]`), `.gitignore`, `.gitattributes` (`*.sh text eol=lf`)
- Test: `tests/test_ayarlar.py`, `tests/conftest.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Ayarlar` alanları: `kok: Path = /srv/kutu`, `calisma: Path = /run/aile-kutusu`, `wifi_adi: str = "AileKutusu"`, `wifi_bant: str = "a"`, `jellyfin_url: str = "http://127.0.0.1:8096/jellyfin"`, `jellyfin_anahtar: Path = /etc/aile-kutusu/jellyfin.key`, `zim_yedek_gb: int = 5`; özellikler `zim`, `filmler`, `diziler`, `video_durum` (= `kok/".video-durum.json"`).
  - `def yukle(yol: Path | None = None) -> Ayarlar` — `yol` yoksa `KUTU_AYAR` ortam değişkeni, o da yoksa `/etc/aile-kutusu/ayarlar.conf`. Dosya yoksa varsayılanlar.
  - `def disk_bagli_mi(a: Ayarlar) -> bool` — `os.path.ismount(a.kok)`; testte `KUTU_DISK_KONTROL=0` ortam değişkeni kontrolü kapatır.
  - Anahtarlar: `KOK`, `CALISMA`, `WIFI_ADI`, `WIFI_BANT`, `JELLYFIN_URL`, `ZIM_YEDEK_GB`.
  - `tests/conftest.py` fikstürü `ayarlar(tmp_path, monkeypatch) -> Ayarlar` (kök ve çalışma `tmp_path` altında, `KUTU_DISK_KONTROL=0`).

- [ ] **Step 1: Failing testleri yaz** — `test_varsayilanlar` (dosya yokken `kok == Path("/srv/kutu")`, `wifi_bant == "a"`), `test_dosyadan_okur` (`KOK="/tmp/x"` tırnaklı değer, `# yorum` satırı, bilinmeyen `FOO=1` yok sayılır → `kok == Path("/tmp/x")`, `zim == Path("/tmp/x/zim")`), `test_ortam_degiskeni` (`KUTU_AYAR` ile dosya seçilir), `test_hatali_sayi` (`ZIM_YEDEK_GB=abc` → `ValueError` ve mesajda `ZIM_YEDEK_GB`).
- [ ] **Step 2:** `pytest tests/test_ayarlar.py -v` → FAIL (modül yok).
- [ ] **Step 3:** `kutu/ayarlar.py`'yi yaz (`shlex.split` ile tek satır `ANAHTAR=değer` ayrıştırma).
- [ ] **Step 4:** `pytest tests/test_ayarlar.py -v` → PASS.
- [ ] **Step 5:** Commit: `git add -- kutu pyproject.toml .gitignore .gitattributes tests && git commit -m "Ayarlar modülü ve proje iskeleti"`

---

### Task 2: Kiwix içerik indirici

**Files:**
- Create: `kutu/icerik.py`, `config/icerik.conf`, `icerik-indir.sh`, `NOTICE`
- Test: `tests/test_icerik.py`, `tests/veri/katalog.xml` (3–4 girdili örnek OPDS parçası, aynı önekin iki sürümü dahil)

**Interfaces:**
- Consumes: `Ayarlar`, `yukle`, `disk_bagli_mi` (Task 1)
- Produces:
  - `@dataclass Satir(klasor: str, onek: str)`; `def listeyi_oku(metin: str) -> list[Satir]`
  - `@dataclass Surum(url: str, dosya: str, boyut: int | None)`
  - `def katalogdan_bul(katalog: str, onek: str) -> Surum | None` — `href="…/<onek>_YYYY-MM[a-z]?.zim.meta4"` + `length="N"`; en yeni sürüm (sözlük sırası); URL `.meta4` olmadan.
  - `def klasorden_bul(html: str, klasor: str, onek: str) -> Surum | None` — katalog erişilemezse `https://download.kiwix.org/zim/<klasor>/` listesi; `boyut=None`.
  - `def yer_yeterli_mi(boyut: int, bos: int, yedek_gb: int) -> bool`
  - `def sha256_dogrula(dosya: Path, sha_metni: str) -> bool` — `sha_metni` Kiwix `.sha256` dosyasının içeriği (`<hash>  <ad>`).
  - `def indir(url: str, hedef: Path) -> None` — `curl -fL --retry 3 -C - -o <hedef>.part`, başarıda yeniden adlandırma; hata → `IndirmeHatasi`.
  - `def eskileri_temizle(klasor: Path, onek: str, tut: str) -> list[Path]` — aynı önekin diğer `.zim` ve `.part` dosyalarını siler.
  - `def kiwix_kutuphanesini_yenile(zim: Path) -> None` — geçici dosyaya `kiwix-manage <tmp> add <tüm .zim>`, sonra `zim/library.xml` üzerine atomik taşıma.
  - `def calistir(a: Ayarlar, liste: Path, katalog_url: str = "https://library.kiwix.org/catalog/v2/entries?count=-1") -> int` — 0 hepsi tamam, 1 en az biri başarısız, 2 disk bağlı değil.
  - `config/icerik.conf`: HAS_Disk `config/content.conf` listesi (tasarım §7.4) aynen; İngilizce Vikipedi maxi **açık**, `survivorlibrary` ve `wikivoyage` kapalı.
  - `icerik-indir.sh`: root kontrolü, `exec python3 -m kutu.icerik "$@"` (`PYTHONPATH=/opt/aile-kutusu`).

- [ ] **Step 1: Failing testleri yaz:**
  - `test_listeyi_oku` — boş satır, `#` satırı, satır sonu yorumu atlanır; `wikipedia wikipedia_tr_all_maxi # ~9 GB` → `Satir("wikipedia","wikipedia_tr_all_maxi")`.
  - `test_katalogdan_en_yeni` — örnek katalogda `_2026-08` ve `_2026-10` → `dosya == "wikipedia_tr_all_maxi_2026-10.zim"`, `boyut` doğru.
  - `test_onek_karismaz` — `wikipedia_en_all_maxi` aranırken `wikipedia_en_all_maxi_medicine_…` veya `wikipedia_en_medicine_maxi_…` dönmez.
  - `test_yer_kontrolu` — `yer_yeterli_mi(10*G, 16*G, 5) is True`, `(12*G, 16*G, 5) is False`.
  - `test_sha256` — doğru hash → True, bozuk → False.
  - `test_indir_yerel_sunucu` — `http.server` ile `tmp_path` dosyası; `indir` sonrası içerik eşit, `.part` kalmaz.
  - `test_eskileri_temizle` — `x_2026-08.zim`, `x_2026-09.zim.part`, `x_2026-10.zim`, `y_2026-01.zim` → yalnız ilk ikisi silinir.
  - `test_disk_bagli_degilse_durur` — `KUTU_DISK_KONTROL` kapalı değil, kök bağlı değil → `calistir` 2 döner, `kok/zim` oluşturulmamış.
- [ ] **Step 2:** `pytest tests/test_icerik.py -v` → FAIL.
- [ ] **Step 3:** `kutu/icerik.py`'yi yaz. Ağ istekleri `urllib.request` ile; `main()` argüman: isteğe bağlı liste yolu (varsayılan `/opt/aile-kutusu/config/icerik.conf`). Her öğede Türkçe ilerleme satırı (`>> wikipedia_tr_all_maxi_2026-10.zim indiriliyor (9.1 GB)`). Her başarılı öğeden sonra `kiwix_kutuphanesini_yenile`. `config/icerik.conf`, `icerik-indir.sh`, `NOTICE` dosyalarını ekle.
- [ ] **Step 4:** `pytest tests/test_icerik.py -v` → PASS.
- [ ] **Step 5:** Commit: `"Kiwix içerik indirici ve içerik listesi"`

---

### Task 3: Video inceleme ve dönüştürme komutu

**Files:**
- Create: `kutu/video.py` (bu görevde yalnız aşağıdaki saf/ffprobe kısımları)
- Test: `tests/test_video_karar.py`, `tests/conftest.py`'ye fikstür `ornek_video(tmp_path)` — ffmpeg `testsrc` + `sine` ile 2 sn'lik klipler üretir.

**Interfaces:**
- Produces:
  - `VIDEO_UZANTILARI = {".mkv",".mp4",".m4v",".avi",".mov",".wmv",".ts",".webm",".mpg",".mpeg"}`
  - `@dataclass Inceleme(akis_indeksi: int, kodek: str, piksel: str, genislik: int, yukseklik: int, sure: float, altyazi_kodekleri: list[str])`
  - `def incele(dosya: Path) -> Inceleme` — `ffprobe -v error -print_format json -show_streams -show_format`; `disposition.attached_pic == 1` olan video akışları atlanır; video akışı yoksa `VideoHatasi`.
  - `def karar(i: Inceleme) -> Literal["dokunma","donustur"]` — Global Constraints'teki kural.
  - `def ffmpeg_komutu(kaynak: Path, hedef: Path, i: Inceleme) -> list[str]` — `-map 0:<akis_indeksi> -map 0:a? -map 0:s? -map 0:t?`, Global Constraints'teki kodlayıcı parametreleri, `-c:a copy`, `-c:s copy` (altyazılarda `mov_text` varsa `-c:s srt`), `-c:t copy`, `-map_metadata 0`, `-nostdin -y`.
  - `def hedef_adi(kaynak: Path) -> Path` — `kaynak.with_suffix(".mkv")`; geçici ad `kaynak.parent / f".{kaynak.stem}.kutu-tmp.mkv"`.

- [ ] **Step 1: Failing testleri yaz:**
  - `test_h264_1080p_dokunulmaz` — libx264 yuv420p 1920×1080 klip → `karar == "dokunma"`.
  - `test_hevc_donusturulur` — libx265 klip → `"donustur"`.
  - `test_10bit_h264_donusturulur` — libx264 `yuv420p10le` (desteklenmiyorsa `pytest.skip`) → `"donustur"`.
  - `test_4k_donusturulur_ve_olceklenir` — `Inceleme(…, yukseklik=2160)` → `"donustur"` ve komutta `scale=-2:1080`; 1080 için `-vf` yok.
  - `test_kapak_resmi_atlanir` — kapak resmi (mjpeg, `-disposition:v:0 attached_pic`) birinci, H.264 ikinci akış olan mkv → `akis_indeksi` H.264 akışı, `kodek == "h264"`.
  - `test_mov_text_srt_olur` — mov_text altyazılı mp4 → komutta `-c:s srt`.
  - `test_komut_gercekten_calisir` — HEVC klip için `ffmpeg_komutu` çalıştırılır → çıktı `incele` ile `kodek == "h264"`, `piksel == "yuv420p"`, ses akışı korunmuş.
  - `test_turkce_ve_ozel_karakterli_ad` — `Esaretin Bedeli (1994) – "Özel".mp4` adlı HEVC klip incelenir ve dönüştürülür; hedef `…"Özel".mkv`.
- [ ] **Step 2:** `pytest tests/test_video_karar.py -v` → FAIL.
- [ ] **Step 3:** Yukarıdaki fonksiyonları yaz (`subprocess.run` argüman listesiyle, `shell=False`).
- [ ] **Step 4:** `pytest tests/test_video_karar.py -v` → PASS.
- [ ] **Step 5:** Commit: `"Video inceleme ve dönüştürme kuralı"`

---

### Task 4: Video hazırlayıcı tarama döngüsü

**Files:**
- Modify: `kutu/video.py`
- Test: `tests/test_video_tara.py`

**Interfaces:**
- Consumes: Task 1 `Ayarlar`, `disk_bagli_mi`; Task 3 fonksiyonları; Task 6 `kutu.jellyfin.kutuphaneyi_yenile(a: Ayarlar) -> bool` (bu görevde enjekte edilebilir parametre olarak, varsayılanı Task 6 fonksiyonu; Task 6 henüz yoksa geç import ile).
- Produces:
  - Kalıcı durum `a.video_durum` JSON: `{"<göreli yol>": {"boyut": int, "mtime": float, "durum": "gozlemde"|"bekliyor"|"dokunma"|"hazir"|"hata", "mesaj": str}}`.
  - Çalışma durumu `a.calisma/"video.json"`: `{"bekleyen": int, "isleniyor": str|null, "duraklatildi_voltaj": bool, "hatalar": [str]}`.
  - `def voltaj_dusuk_mu(komut: Sequence[str] = ("vcgencmd","get_throttled")) -> bool` — `throttled=0x…` bit 0; komut yoksa False.
  - `def adaylar(a: Ayarlar) -> list[Path]` — `filmler` ve `diziler` altında özyinelemeli, `VIDEO_UZANTILARI`, gizli dosyalar / `._*` / `*.kutu-tmp.*` / `.part` / `.crdownload` hariç.
  - `def tara(a: Ayarlar, simdi: Callable[[], float] = time.time, voltaj: Callable[[], bool] = voltaj_dusuk_mu, yenile: Callable[[Ayarlar], bool] = …) -> dict` — bir geçiş; `video.json` içeriğini döner.
  - Kararlılık kuralı: dosya ilk görüldüğünde `gozlemde`; sonraki taramada boyut ve mtime aynı **ve** `simdi() - mtime >= 60` ise işlenir.
  - Dönüştürme: geçici ada yaz → başarıda `os.replace` ile `hedef_adi`, kaynak `.mkv` değilse kaynağı sil; dosya sahibi/grubu ve izinleri kaynaktan kopyala. ffmpeg çalışırken her 10 sn voltaj kontrolü; düşükse süreci sonlandır, geçiciyi sil, `bekliyor` bırak, `duraklatildi_voltaj=True`, taramayı bitir.
  - Hata: geçici sil, orijinale dokunma, `hata` + ffmpeg stderr son satırı; boyut/mtime değişmedikçe tekrar deneme.
  - Silinen dosyaların kaydı durumdan çıkarılır. Bir şey değiştiyse `yenile(a)` çağrılır.
  - `main()`: `python3 -m kutu.video tara`; disk bağlı değilse mesaj ve çıkış kodu 2.
- Ayrıca: `fcntl.flock` ile `a.calisma/"video.kilit"` — ikinci örnek hemen çıkar.

- [ ] **Step 1: Failing testleri yaz** (sahte saat ve sahte voltaj/yenile ile):
  - `test_kopyalanan_dosya_beklenir` — 1. tarama `gozlemde`; dosya büyütülür, 2. tarama yine `gozlemde`; saat +61 sn, 3. tarama işler.
  - `test_h264_dokunulmaz_ve_yenileme` — H.264 klip → `dokunma`, dosya değişmemiş, `yenile` bir kez çağrılmış.
  - `test_hevc_donusur_ve_mkv_olur` — `film.mp4` (HEVC) → `film.mkv` H.264, `film.mp4` yok, durum `hazir`.
  - `test_bozuk_dosya_hata_ve_tekrar_yok` — rastgele baytlı `bozuk.mkv` → `hata`, dosya aynen duruyor, `*.kutu-tmp.*` yok; sonraki taramada ffmpeg çağrılmıyor (monkeypatch sayacı).
  - `test_voltaj_duraklatir` — voltaj sahtesi True → hiçbir dönüştürme başlamaz, `duraklatildi_voltaj` True, dosya `bekliyor`.
  - `test_gizli_ve_gecici_dosyalar_atlanir` — `._film.mkv`, `.film.kutu-tmp.mkv`, `film.mkv.part` aday değil.
  - `test_disk_bagli_degilse_tarama_yok` — disk kontrolü açık, kök bağlı değil → kod 2, `filmler/` ve durum dosyası oluşturulmamış.
  - `test_ikinci_ornek_cikar` — kilit tutulurken `tara` hemen döner, iş yapmaz.
- [ ] **Step 2:** `pytest tests/test_video_tara.py -v` → FAIL.
- [ ] **Step 3:** Yukarıdakileri `kutu/video.py`'ye ekle (ffmpeg `subprocess.Popen` + 10 sn `wait(timeout)` döngüsü).
- [ ] **Step 4:** `pytest tests/ -v` → hepsi PASS.
- [ ] **Step 5:** Commit: `"Video hazırlayıcı tarama döngüsü"`

---

### Task 5: Durum toplayıcı

**Files:**
- Create: `kutu/durum.py`, `durum.sh`
- Test: `tests/test_durum.py`

**Interfaces:**
- Consumes: Task 1; Task 4'ün `video.json` biçimi.
- Produces:
  - `def throttled_coz(deger: int) -> dict` → `{"simdi_dusuk": bit0, "daha_once_dusuk": bit16, "simdi_kisildi": bit2, "daha_once_kisildi": bit18}`.
  - `def adaptor_5a_mi(yol: Path = Path("/proc/device-tree/chosen/power/max_current")) -> bool | None` — 4 bayt big-endian; ≥ 5000 → True; dosya yoksa None.
  - `def usb_hizi(blok_aygit: str, sys_kok: Path = Path("/sys")) -> int | None` — `/sys/class/block/<aygıt>` gerçek yolundan yukarı çıkıp ilk `speed` dosyası (Mbps).
  - `def kitaplari_oku(library_xml: Path) -> list[dict]` → her `<book>` için `{"ad": <path dosya adı .zim'siz>, "baslik": title, "dil": language, "url": "/wiki/content/<ad>"}`; dosya yoksa `[]`.
  - `def uyarilari_uret(d: dict) -> list[str]` — Türkçe metinler (tam olarak):
    - disk bağlı değil: `"Disk bulunamadı. SSD takılı mı? Takılıysa kutuyu yeniden başlatın."`
    - doluluk ≥ %90: `f"Disk dolmak üzere (%{yuzde} dolu)."`
    - `simdi_dusuk` veya `daha_once_dusuk`: `"Güç yetersiz (düşük voltaj). Resmi 27 W adaptörü kullanın."`
    - `adaptor_5a is False`: `"Adaptör 5 A bildirmiyor; SSD'ye yeterli güç gitmeyebilir."`
    - `ssd_usb_mbps` < 5000: `"SSD yavaş porta takılı. Mavi (USB 3) porta takın."`
    - sıcaklık ≥ 80: `f"Kutu çok ısındı ({sicaklik:.0f} °C). Havalandırmayı kontrol edin."`
    - kapalı servis: `f"{ad} çalışmıyor."` (ad: `Vikipedi (Kiwix)`, `Filmler (Jellyfin)`, `Web sunucusu`, `Ağ klasörleri (Samba)`)
    - video hataları: `f"{n} video hazırlanamadı."`
    - SSD yıpranma ≥ %80: `f"SSD yıpranmış (%{n}). Yedeğini alıp değiştirmeyi düşünün."`
  - `def topla(a: Ayarlar) -> dict` — anahtarlar: `zaman`, `wifi_adi`, `disk{bagli,toplam,bos,yuzde_dolu}`, `sicaklik`, `voltaj`, `adaptor_5a`, `ssd_usb_mbps`, `ssd_yipranma`, `servisler{kiwix,jellyfin,nginx,smbd}`, `kitaplar`, `video`, `uyarilar`. Sistem komutları (`vcgencmd measure_temp`, `systemctl is-active`, `findmnt`, `smartctl -j -a`) yoksa ilgili alan `None`.
  - `main()`: `yaz` → `a.calisma/"durum.json"` atomik; `metin` → Türkçe özet, uyarı varsa çıkış 1.
  - `durum.sh`: `exec python3 -m kutu.durum metin`.

- [ ] **Step 1: Failing testleri yaz:** `test_throttled_coz` (`0x50005` → dört alan True; `0x0` → hepsi False), `test_adaptor_5a` (`struct.pack(">I",5000)` → True, `3000` → False, yok → None), `test_usb_hizi_sahte_sysfs` (tmp sysfs ağacında `speed=5000` → 5000), `test_kitaplari_oku` (örnek library.xml → `url == "/wiki/content/wikipedia_tr_all_maxi_2026-10"`), `test_disk_yok_uyarisi`, `test_uyari_metinleri` (her koşul için yukarıdaki tam metin), `test_topla_komutlar_yokken` (`PATH` boş → hata yok, alanlar `None`), `test_yaz_atomik_json` (`json.loads` başarılı).
- [ ] **Step 2:** `pytest tests/test_durum.py -v` → FAIL.
- [ ] **Step 3:** `kutu/durum.py` ve `durum.sh`'yi yaz.
- [ ] **Step 4:** `pytest tests/ -v` → PASS.
- [ ] **Step 5:** Commit: `"Durum toplayıcı ve durum.sh"`

---

### Task 6: Jellyfin kurulum istemcisi

**Files:**
- Create: `kutu/jellyfin.py`
- Test: `tests/sahte_jellyfin.py` (bellek içi `http.server` sahtesi, gelen istekleri kaydeder), `tests/test_jellyfin.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `class Istemci(url: str, belirtec: str | None = None)`; `istek(yontem: str, yol: str, govde: Any = None, sorgu: dict | None = None) -> Any` — başlık `Authorization: MediaBrowser Client="AileKutusu", Device="kutu", DeviceId="aile-kutusu", Version="1.0"` (+ `, Token="…"`); JSON yanıt veya `None`; HTTP hatası → `JellyfinHatasi(durum, govde)`.
  - `def sihirbazi_tamamla(url: str, yonetici: str, sifre: str) -> None` — `GET /System/Info/Public` `StartupWizardCompleted` True ise hiçbir şey yapma; aksi halde sırayla: `POST /Startup/Configuration {UICulture:"tr", MetadataCountryCode:"TR", PreferredMetadataLanguage:"tr"}`, `GET /Startup/User`, `POST /Startup/User {Name, Password}`, `POST /Startup/RemoteAccess {EnableRemoteAccess:true, EnableAutomaticPortMapping:false}`, `POST /Startup/Complete`.
  - `def giris(url: str, kullanici: str, sifre: str) -> str` — `POST /Users/AuthenticateByName {Username, Pw}` → `AccessToken`.
  - `def api_anahtari(ist: Istemci) -> str` — `GET /Auth/Keys` içinde `AppName == "AileKutusu"` varsa onu, yoksa `POST /Auth/Keys?app=AileKutusu` sonra tekrar oku.
  - `def kullanicilari_ayarla(ist: Istemci, adlar: list[str]) -> None` — `adlar + ["Misafir"]`; eksik olanı `POST /Users/New {Name}` (şifresiz); her kullanıcı (yönetici dahil) için `GET /Users/{id}` → `Policy`'yi Global Constraints değerleriyle güncelle → `POST /Users/{id}/Policy`; yönetici dışındakilerde `IsAdministrator=false`, `EnableContentDeletion=false`.
  - `def kutuphaneleri_ayarla(ist: Istemci, filmler: Path, diziler: Path) -> None` — `GET /Library/VirtualFolders`; eksikse `POST /Library/VirtualFolders?name=Filmler&collectionType=movies&refreshLibrary=false` gövde `{"LibraryOptions": {"PathInfos":[{"Path": "<yol>"}], "PreferredMetadataLanguage":"tr", "MetadataCountryCode":"TR"}}`; aynı şekilde `Diziler` / `tvshows`.
  - `def base_url_ayarla(ist: Istemci, base: str = "/jellyfin") -> bool` — `GET/POST /System/Configuration/network`, `BaseUrl` farklıysa yaz ve True dön (yeniden başlatma gerekir).
  - `def kutuphaneyi_yenile(a: Ayarlar) -> bool` — anahtar dosyasından belirteç, `POST {a.jellyfin_url}/Library/Refresh`; her hata → False (asla istisna fırlatmaz).
  - `main()`: `python3 -m kutu.jellyfin kur --url http://127.0.0.1:8096 --yonetici <ad> --aile "Ali,Ayşe"`; şifre `JELLYFIN_SIFRE` ortamından; sunucu hazır olana kadar `GET /System/Info/Public` ile 120 sn bekler; sonunda anahtarı `a.jellyfin_anahtar`'a (izin 640) yazar; base URL değiştiyse çıkış kodu 10 (kur.sh yeniden başlatır).

- [ ] **Step 1: Failing testleri yaz** (sahte sunucuya karşı): `test_sihirbaz_sirasi` (beş isteğin sırası ve gövdeleri), `test_sihirbaz_tamamsa_dokunmaz`, `test_kullanicilar_ve_politika` (`Ali`, `Ayşe`, `Misafir` oluşturulur; her politikada `EnableVideoPlaybackTranscoding is False`), `test_kullanicilar_ikinci_kez_tekrar_olusmaz`, `test_kutuphaneler_bir_kez` (iki çağrı → bir POST/kütüphane), `test_api_anahtari_yeniden_kullanilir`, `test_base_url_degisince_true`, `test_yenile_hata_yutulur` (sunucu kapalı → False).
- [ ] **Step 2:** `pytest tests/test_jellyfin.py -v` → FAIL.
- [ ] **Step 3:** `kutu/jellyfin.py`'yi yaz (`urllib.request`).
- [ ] **Step 4:** `pytest tests/ -v` → PASS.
- [ ] **Step 5:** Commit: `"Jellyfin kurulum istemcisi"`

> Not: Uç nokta adları Jellyfin 10.10/10.11 OpenAPI'sine göredir; gerçek sunucuda doğrulama Task 9'daki Pi kontrol listesindedir.

---

### Task 7: Ana sayfa

**Files:**
- Create: `www/index.html`, `www/stil.css`, `www/ana.js`
- Test: `tests/web/ana-sayfa.test.mjs` (node:test + Playwright; küçük Node HTTP sunucusu `www/`'yi ve `/durum.json`'u fikstürden sunar), `tests/web/durum-ornek.json`, `tests/web/durum-uyarili.json`

**Interfaces:**
- Consumes: Task 5 `durum.json` biçimi.
- Produces: `/`, `/stil.css`, `/ana.js`. Bağlantılar: `/wiki/` (tüm arşivler), her kitap için `kitap.url`, `/jellyfin/`.

- [ ] **Step 1: Failing testleri yaz:**
  - `başlık ve bölümler` — `h1` "Aile Kutusu"; "Bilgi", "Filmler ve Diziler", "Kutu Durumu" başlıkları görünür.
  - `kitap kartları` — örnek durumda 3 kitap → 3 kart, ilki `href="/wiki/content/wikipedia_tr_all_maxi_2026-10"`, metinde "Vikipedi"; "Tüm arşivler" → `/wiki/`.
  - `film düğmesi` — `href="/jellyfin/"`.
  - `uyarılar` — uyarılı fikstürde kırmızı uyarı alanı görünür ve "Disk dolmak üzere (%93 dolu)." içerir; uyarısız fikstürde alan gizli.
  - `video kuyruğu` — `video.bekleyen=2, isleniyor="Friends S01E01.mkv"` → "2 video hazırlanıyor" ve dosya adı görünür.
  - `durum alınamazsa` — `/durum.json` 404 → "Durum bilgisi alınamadı" görünür, film düğmesi ve `/wiki/` bağlantısı yine çalışır.
  - `mobil` — 390×844 görünümde `document.documentElement.scrollWidth <= 390`; dokunma hedefleri ≥ 44 px yükseklik.
  - `dış kaynak yok` — sayfa yüklenirken `localhost` dışına hiçbir istek gitmez.
- [ ] **Step 2:** `node --test tests/web/` → FAIL.
- [ ] **Step 3:** Sayfayı yaz: sade, yüksek kontrast, sistem fontu; adres bilgisi (`http://kutu.lan` · `http://10.42.0.1`) ve Wi-Fi adı altbilgide; durum 60 sn'de bir yenilenir.
- [ ] **Step 4:** `node --test tests/web/` → PASS. Ayrıca bir ekran görüntüsü al (`deviceScaleFactor: 2`, mobil) ve kullanıcıya göster.
- [ ] **Step 5:** Commit: `"Türkçe ana sayfa"`

---

### Task 8: Sistem yapılandırma dosyaları

**Files:**
- Create: `sistem/nginx/aile-kutusu.conf`, `sistem/samba/aile-kutusu.conf`, `sistem/dnsmasq/kutu.conf`, `sistem/journald/kutu.conf`, `sistem/systemd/kiwix.service`, `sistem/systemd/kutu-video.service`, `sistem/systemd/kutu-video.timer`, `sistem/systemd/kutu-durum.service`, `sistem/systemd/kutu-durum.timer`, `sistem/systemd/jellyfin.service.d/kutu.conf`, `sistem/tmpfiles/aile-kutusu.conf`
- Test: `tests/test_yapilandirma.py` (araç yoksa `pytest.skip`; konteynerde önce `apt-get install -y nginx samba-common-bin shellcheck`)

**Interfaces:**
- Consumes: Global Constraints yolları/portları; Task 2/4/5 `python3 -m` komutları.
- Produces (içerik kararları):
  - nginx: `listen 80 default_server; server_name kutu.lan 10.42.0.1 _;` kök `/opt/aile-kutusu/www`; `location = /durum.json { alias /run/aile-kutusu/durum.json; add_header Cache-Control no-store; }`; `location /wiki/ → proxy_pass http://127.0.0.1:8080;`; `location /jellyfin` → `http://127.0.0.1:8096` (WebSocket `Upgrade`/`Connection` başlıkları, `proxy_buffering off`, `client_max_body_size 20M`); `location = / ` index.
  - Samba: `[Filmler]` → `/srv/kutu/filmler`, `[Diziler]` → `/srv/kutu/diziler`; `valid users = kutu`, `read only = no`, `force group = kutu`, `create mask = 0664`, `directory mask = 2775`, `vfs objects = fruit streams_xattr`, `fruit:metadata = stream`, `fruit:veto_appledouble = yes`; global'e `include` satırıyla eklenir.
  - dnsmasq: `address=/kutu.lan/10.42.0.1`.
  - journald: `[Journal]\nStorage=volatile\nRuntimeMaxUse=50M`.
  - kiwix.service: `User=kutu`, `RequiresMountsFor=/srv/kutu`, `ExecStart=/usr/bin/kiwix-serve --library --monitorLibrary --urlRootLocation /wiki --address 127.0.0.1 --port 8080 /srv/kutu/zim/library.xml`, `Restart=on-failure`.
  - kutu-video.service: `Type=oneshot`, `User=kutu`, `Environment=PYTHONPATH=/opt/aile-kutusu`, `ExecStart=/usr/bin/python3 -m kutu.video tara`, `Nice=15`, `IOSchedulingClass=idle`, `CPUQuota=300%`, `RequiresMountsFor=/srv/kutu`; timer `OnBootSec=2min`, `OnUnitInactiveSec=2min`.
  - kutu-durum.service: `Type=oneshot`, `ExecStart=… -m kutu.durum yaz` (root; `smartctl` için); timer `OnBootSec=30s`, `OnUnitActiveSec=1min`.
  - tmpfiles (`sistem/tmpfiles/aile-kutusu.conf` → `/etc/tmpfiles.d/`): `d /run/aile-kutusu 0775 root kutu -` — video (kutu) ve durum (root) servisleri aynı klasöre yazar.
  - jellyfin drop-in: `[Unit] RequiresMountsFor=/srv/kutu`, `[Service] Environment="JELLYFIN_DATA_DIR=/srv/kutu/jellyfin/veri" "JELLYFIN_CACHE_DIR=/srv/kutu/jellyfin/onbellek"`, `SupplementaryGroups=kutu`.

- [ ] **Step 1: Failing testleri yaz:** `test_nginx_gecerli` (geçici `nginx.conf` içinde `include` edip `nginx -t -p <tmp> -c …` → çıkış 0), `test_nginx_yollar` (metinde `/wiki/`, `/jellyfin`, `/durum.json`, `Upgrade` var), `test_samba_gecerli` (`testparm -s` ile geçici tam smb.conf → çıkış 0 ve `[Filmler]`, `[Diziler]` görünür), `test_systemd_birimleri` (`systemd-analyze verify` varsa çalışır; yoksa her biri `configparser` ile okunup `ExecStart` ve `RequiresMountsFor=/srv/kutu` kontrol edilir), `test_kabuk_betikleri` (tüm `*.sh` için `shellcheck -S warning` → 0).
- [ ] **Step 2:** `pytest tests/test_yapilandirma.py -v` → FAIL.
- [ ] **Step 3:** Dosyaları yaz.
- [ ] **Step 4:** `pytest tests/ -v` → PASS.
- [ ] **Step 5:** Commit: `"Sistem yapılandırma dosyaları"`

---

### Task 9: SSD hazırlama ve ana kurulum betiği

**Files:**
- Create: `ssd-hazirla.sh`, `kur.sh`, `docs/pi-kontrol-listesi.md`
- Test: `tests/test_yapilandirma.py::test_kabuk_betikleri` (shellcheck), `tests/test_kur.py`

**Interfaces:**
- Consumes: Task 2/5/6/8 dosya ve komutları.
- Produces:
  - `ssd-hazirla.sh <aygıt>`: root; aygıt kök dosya sisteminin diski ise reddet; `lsblk` göster; zaten `LABEL=KUTU` ext4 ise biçimlendirmeden geç; değilse `EVET` yazılmadıkça çıkış; GPT + tek bölüm + `mkfs.ext4 -L KUTU`; `/etc/fstab`'a (yoksa) `UUID=… /srv/kutu ext4 defaults,noatime,nofail,x-systemd.device-timeout=10s 0 2`; bağla; `zim filmler diziler jellyfin` klasörleri.
  - `kur.sh` adımları (her biri ayrı fonksiyon, her biri tekrar çalıştırılabilir), sırasıyla:
    1. `kontrol` — root; `/srv/kutu` bağlı değilse `ssd-hazirla.sh` talimatıyla çık; internet yoksa çık; Pi 5 değilse uyarı.
    2. `sorular` — `/etc/aile-kutusu/ayarlar.conf` varsa Wi-Fi adı/bandı oradan; yoksa sor. Wi-Fi şifresi (≥8, iki kez), Samba şifresi, Jellyfin yönetici adı/şifresi, aile adları (virgüllü) her çalıştırmada sorulur ama boş bırakılırsa ilgili adım atlanır (yeniden kurulumda mevcut değerler korunur).
    3. `paketler` — `apt-get install -y nginx kiwix-tools samba ffmpeg smartmontools curl python3`; Jellyfin resmi deposu (`https://repo.jellyfin.org`, imza anahtarı `/etc/apt/keyrings/jellyfin.gpg`, `deb [signed-by=…] https://repo.jellyfin.org/debian <codename> main`) + `jellyfin`.
    4. `kullanici` — sistem kullanıcısı/grubu `kutu`; `kutu` → `video` grubu; `jellyfin` → `kutu` grubu; `smbpasswd -a kutu` (şifre verildiyse); `/srv/kutu/{filmler,diziler}` sahibi `kutu:kutu`, `2775`.
    5. `dosyalar` — `kutu/`, `www/`, `config/` → `/opt/aile-kutusu`; tmpfiles dosyası + `systemd-tmpfiles --create` (`rsync --delete` yoksa `cp -a`); `ayarlar.conf` yaz; boşsa `zim/library.xml` = `<library version="20110515"></library>`.
    6. `wifi` — `raspi-config nonint do_wifi_country TR`; `nmcli` ile `AileKutusu` bağlantısını sil-yeniden oluştur: `type wifi ifname wlan0 ssid <ad> mode ap 802-11-wireless.band <a|bg> 802-11-wireless.channel <36|6> ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method disabled wifi-sec.key-mgmt wpa-psk wifi-sec.psk <şifre> autoconnect yes`; dnsmasq dosyası; `nmcli con up`.
    7. `servisler` — Task 8 dosyalarını yerine koy, `/etc/nginx/sites-enabled/default` kaldır, smb.conf'a `include` ekle (yoksa), `systemctl daemon-reload`, `enable --now nginx smbd kiwix kutu-video.timer kutu-durum.timer`, `systemctl restart systemd-journald`.
    8. `jellyfin` — drop-in sonrası `restart jellyfin`; `JELLYFIN_SIFRE=… python3 -m kutu.jellyfin kur …`; çıkış 10 ise `restart jellyfin`; anahtar dosyası `root:kutu 0640` (video servisi okuyabilsin).
    9. `usb_wifi` — `wlan1` varsa "Ev Wi-Fi'sine bağlanmak ister misiniz?" → `nmcli dev wifi connect <ssid> password <şifre> ifname wlan1`.
    10. `son` — `durum.sh`; adresleri ve Wi-Fi adını Türkçe yazdır.
  - Çıktı biçimi: her adım `==> <Türkçe adım adı>`; hata → `HATA: …` ve çıkış ≠ 0 (`set -Eeuo pipefail` + `trap`).
  - `docs/pi-kontrol-listesi.md`: gerçek Pi'de elle doğrulanacaklar (ağ görünüyor mu, telefon bağlanıyor mu, `kutu.lan` açılıyor mu, Vikipedi araması, Jellyfin girişinde profiller, H.264 film doğrudan oynuyor mu — Jellyfin "Oynatma bilgisi"nde *Direct Play*, 3 cihazda aynı anda 1080p, HEVC örneğin dönüştürülmesi, fişi çekip tekrar açma, SSD çıkarılıp açma → uyarı).

- [ ] **Step 1: Failing testleri yaz:** `tests/test_kur.py`: `test_kur_fonksiyonlari_tanimli` (`bash -n kur.sh` → 0; metinde on fonksiyon adı geçer), `test_ssd_kok_diski_reddeder` (`ssd-hazirla.sh` için `findmnt` ve `lsblk` sahte `PATH` betikleri; kök disk verilince çıkış ≠ 0 ve "sistem diski" mesajı), `test_ssd_evet_olmadan_bicimlendirmez` (stdin `hayır` → `mkfs.ext4` sahtesi hiç çağrılmaz), `test_kur_root_degilse_cikar` (`kur.sh` root kontrolünde `${KUR_TEST_EUID:-$EUID}` kullanır; `KUR_TEST_EUID=1000` → çıkış ≠ 0, mesaj "sudo ile çalıştırın").
- [ ] **Step 2:** `pytest tests/test_kur.py -v` → FAIL.
- [ ] **Step 3:** `ssd-hazirla.sh`, `kur.sh`, `docs/pi-kontrol-listesi.md`'yi yaz.
- [ ] **Step 4:** `pytest tests/ -v` → PASS (shellcheck dahil).
- [ ] **Step 5:** Commit: `"SSD hazırlama ve kurulum betiği"`

---

### Task 9b: Video rehber arşivleri ve "Rehberler" kütüphanesi

*(Kullanıcı isteği, 2026-12-15: iFixit + önemli eğitim videoları; Crash Course açık.)*

**Files:**
- Modify: `config/icerik.conf`, `kutu/video.py`, `kutu/jellyfin.py`, `sistem/samba/aile-kutusu.conf`, `ssd-hazirla.sh`, `kur.sh`, `docs/pi-kontrol-listesi.md`
- Test: `tests/test_icerik.py`, `tests/test_video_tara.py`, `tests/test_jellyfin.py`, `tests/test_yapilandirma.py`, `tests/test_kur.py`

**Interfaces:**
- Consumes: Task 2 `listeyi_oku`; Task 4 `adaylar`; Task 6 `kutuphaneleri_ayarla`; Task 8 samba dosyası; Task 9 klasör oluşturma.
- Produces:
  - `config/icerik.conf` yeni bölüm `# --- Video rehberler / Video tutorials ---` (her satırda yaklaşık boyut yorumu), satırlar tam olarak:
    - `videos          canadian-prepper_en_bugoutconcepts      # ~2.9 GB`
    - `videos          canadian-prepper_en_preppingfood        # ~2.2 GB`
    - `videos          canadian-prepper_en_winterprepping      # ~1.3 GB`
    - `videos          urban-prepper_en_all                    # ~2.2 GB`
    - `other           trueprepper.com_en_all                  # ~1.4 GB`
    - `ted             ted_mul_natural-disaster                # ~0.7 GB`
    - `ted             ted_mul_water                           # ~0.9 GB`
    - `ted             ted_mul_health                          # ~7.8 GB`
    - `ted             ted_mul_food                            # ~2.3 GB`
    - `other           crashcourse_en_all                      # ~24.8 GB`
    - `wikipedia       wikipedia_en_knots_maxi                 # ~10 MB`
    - `other           scoutwiki.org_en_all_maxi               # ~30 MB`
  - `Ayarlar.rehberler` özelliği → `kok / "rehberler"`.
  - `video.adaylar(a)` `filmler`, `diziler` **ve** `rehberler` altında arar.
  - `kutuphaneleri_ayarla(ist, filmler, diziler, rehberler)` üçüncü kütüphane `Rehberler`, `collectionType=homevideos`.
  - Samba `[Rehberler]` → `/srv/kutu/rehberler`, diğer iki paylaşımla aynı ayarlar.
  - `ssd-hazirla.sh` ve `kur.sh` `rehberler` klasörünü `filmler`/`diziler` ile aynı sahiplik ve izinle oluşturur; `kur.sh` Jellyfin `kur` çağrısına yeni yolu geçirir.

- [ ] **Step 1: Failing testleri yaz:** `test_icerik_listesi_video_rehberler` (listeyi_oku sonucu yukarıdaki 12 öneki içerir, `crashcourse_en_all` yorum satırı değildir), `test_rehberler_taranir` (rehberler altındaki HEVC klip dönüştürülür), `test_kutuphaneler_rehberler` (sahte Jellyfin'de `Rehberler`/`homevideos` bir kez oluşturulur), `test_samba_rehberler` (testparm çıktısında `[Rehberler]`), `test_ssd_rehberler_klasoru` (sahte ortamda klasör oluşur).
- [ ] **Step 2:** `pytest -q` → yeni testler FAIL.
- [ ] **Step 3:** Değişiklikleri yap; `docs/pi-kontrol-listesi.md`'ye "Rehberler rafı görünüyor mu" maddesi.
- [ ] **Step 4:** `pytest -q` → PASS.
- [ ] **Step 5:** Commit: `"Video rehber arşivleri ve Rehberler kütüphanesi"`

---

### Task 9c: Oyunlar

*(Kullanıcı isteği, 2026-12-15: sudoku, basit üçlü eşleştirme vb.)*

**Files:**
- Create: `www/oyunlar/index.html`, `www/oyunlar/ortak.css`, `www/oyunlar/sudoku.html`, `www/oyunlar/sudoku.js`, `www/oyunlar/sudoku-mantik.js`, `www/oyunlar/uclu.html`, `www/oyunlar/uclu.js`, `www/oyunlar/uclu-mantik.js`, `www/oyunlar/hafiza.html`, `www/oyunlar/hafiza.js`, `www/oyunlar/adam-asmaca.html`, `www/oyunlar/adam-asmaca.js`, `www/oyunlar/kelimeler.js`
- Modify: `www/index.html`, `www/ana.js` veya `www/stil.css` (yalnızca "Oyunlar" bölümü için)
- Test: `tests/web/oyun-mantik.test.mjs` (saf mantık, node:test), `tests/web/oyunlar.test.mjs` (Playwright)

**Interfaces:**
- Produces:
  - `sudoku-mantik.js` (ES modülü): `export function bulmacaUret(zorluk: "kolay"|"orta"|"zor", rastgele?: () => number): {bulmaca: number[81], cozum: number[81]}` (boş = 0; ipucu sayısı kolay 40–45, orta 32–36, zor 26–30; **tek çözümlü**); `export function cozumSayisi(tahta: number[81], sinir = 2): number`; `export function hataliHucreler(tahta: number[81]): Set<number>`.
  - `uclu-mantik.js`: 8×8 tahta, 6 taş türü (renk **ve** şekil farklı); `export function yeniTahta(rastgele?): number[][]` (başlangıçta hazır eşleşme yok ve en az bir geçerli hamle var); `export function eslesmeleriBul(tahta): Array<[satir, sutun]>` (yatay/dikey 3+); `export function takasGecerliMi(tahta, a, b): boolean` (komşu ve eşleşme oluşturuyor); `export function coz(tahta, rastgele?): {tahta, puan, zincir}` (patlat → düşür → doldur, zincirleme; puan = patlayan taş × 10 × zincir sırası); `export function hamleVarMi(tahta): boolean` (yoksa oyun tahtayı karıştırır).
  - Oyun adı "Üçle Patlat": özgün ad ve görünüm; Candy Crush adı, karakterleri, bölümleri, görselleri kullanılmaz. Taşlar CSS/SVG şekiller (daire, kare, üçgen, elmas, yıldız, kalp).
  - Hafıza Kartları: 4×4 (kolay) / 4×6 (zor), emoji yerine SVG/CSS simgeler, hamle sayacı.
  - Adam Asmaca: `kelimeler.js` en az 150 Türkçe günlük kelime (büyük harf, Türk alfabesi `ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ`), ekran klavyesi, 6 hak; `İ/I` doğru eşlenir (`toLocaleUpperCase("tr")`).
  - Hepsi: Türkçe, dokunmatik öncelikli (en az 44 px hedefler), 390×844'te yatay kaydırma yok, dış istek yok, en iyi skor `localStorage` (`oyun:<ad>:enIyi`), her sayfada "← Ana sayfa" ve "Oyunlar" bağlantısı; `www/oyunlar/index.html` dört oyun kartı.
  - Ana sayfaya "Oyunlar" bölümü (Bilgi'den sonra, Kutu Durumu'ndan önce) → `/oyunlar/`.

- [ ] **Step 1: Failing testleri yaz:** `oyun-mantik.test.mjs`: üç zorlukta 5'er bulmaca → `cozumSayisi(bulmaca) === 1`, ipucu sayısı aralıkta, `cozum` geçerli sudoku; `hataliHucreler` satır/sütun/kutu çakışmasını bulur; Üçle Patlat: `yeniTahta` 50 kez → hazır eşleşme yok ve `hamleVarMi` true; bilinen tahtada `eslesmeleriBul` doğru koordinatlar; `takasGecerliMi` komşu olmayan/eşleşmesiz takası reddeder; `coz` sonrası tahtada eşleşme ve boş hücre yok, zincir puanı doğru. `oyunlar.test.mjs`: her oyun sayfası açılır, konsol hatası yok, dış istek yok, mobilde yatay kaydırma yok; sudoku'da bir hücreye yanlış rakam girilince hata işareti; adam asmaca'da harfe basınca harf devre dışı kalır; ana sayfada `/oyunlar/` bağlantısı.
- [ ] **Step 2:** `node --test "tests/web/*.test.mjs"` → yeni testler FAIL.
- [ ] **Step 3:** Oyunları yaz; mantık modülleri DOM'a dokunmaz.
- [ ] **Step 4:** Testler PASS; her oyunun mobil ekran görüntüsünü al (`deviceScaleFactor: 2`) ve kontrol et.
- [ ] **Step 5:** Commit: `"Oyunlar: Sudoku, Üçle Patlat, Hafıza Kartları, Adam Asmaca"`

---

### Task 10: Belgeler

**Files:**
- Create: `README.md`, `docs/kullanim.md`
- Test: `tests/test_belgeler.py`

**Interfaces:**
- Consumes: tüm betik adları ve adresler.
- Produces:
  - `README.md` (Türkçe): ne olduğu, alışveriş listesi (Pi 5 4 GB, **5 V/5 A resmi 27 W adaptör**, resmi kasa, 1 TB veya üzeri USB 3 SSD (kendi güç kablosu olmayan), 32 GB microSD, isteğe bağlı USB Wi-Fi), kurulum adımları (tasarım §7.7 sırası, tam komutlarla), güncelleme (`git pull && sudo ./kur.sh`), sorun giderme (`durum.sh` çıktısındaki her uyarının anlamı), lisans/NOTICE.
  - `docs/kullanim.md` (aile için, teknik terim yok): Wi-Fi'ye bağlanma; ana sayfa; Vikipedi'de arama; Filmler ve Diziler'de profil seçme; **Windows'ta** ve **Mac'te** "Filmler"/"Diziler" klasörünü açıp dosya sürükleme (adım adım; adres `\\kutu.lan` / `smb://kutu.lan`, kullanıcı `kutu`); adlandırma örnekleri (tasarım §7.5); altyazı `.tr.srt`; "Kutu yedek değildir"; afişler için ara sıra kablo/Wi-Fi ile internet; kutuyu kapatma (`sudo poweroff` veya fişten — ama tercihen kapatarak).

- [ ] **Step 1: Failing test yaz:** `test_readme_komutlari_gercek` — README'deki her `sudo ./<betik>` adı depoda var; `test_kullanim_iki_isletim_sistemi` — `kullanim.md` "Windows" ve "Mac" başlıklarını ve `\\kutu.lan`, `smb://kutu.lan` içerir.
- [ ] **Step 2:** `pytest tests/test_belgeler.py -v` → FAIL.
- [ ] **Step 3:** Belgeleri yaz.
- [ ] **Step 4:** `pytest tests/ -v` ve `node --test tests/web/` → hepsi PASS.
- [ ] **Step 5:** Commit: `"Kurulum ve kullanım belgeleri"`

---

### Task 11: VanBox tasarımının uygulanması

*(Kullanıcı tasarım kiti, 2026-12-15: `tasarim/VanBox_Kit/` — README.md, AGENT_PROMPT.md, tokens.json, ui/tokens.css, ui/index.html prototipi ve ekran görüntüleri, brand/, icons/, game/.)*

**Files:**
- Create: `tasarim/VanBox_Kit/**` (kitin kendisi, kaynak olarak), `www/marka/` (kullanılan logo/ikon/favicon/PNG'ler), `www/ikonlar/` veya inline SVG, `www/tokens.css`, `www/manifest.webmanifest`, `www/oyunlar/taslar/` (6 kamp taşı + mono)
- Modify: `www/index.html`, `www/stil.css`, `www/ana.js`, `www/oyunlar/*` (ortak görünüm + Üçle Patlat taşları), `kutu/jellyfin.py` (marka: LoginDisclaimer + CustomCss), `kur.sh` (varsayılan SSID `VanBox`), `icerik-indir.sh` (R23), `README.md`, `docs/kullanim.md`, `docs/pi-kontrol-listesi.md`, ilgili testler

**Interfaces / kararlar:**
- Kullanıcıya görünen ad **VanBox**, slogan "Yolculukta bilgi ve eğlence hep yanında.", varsayılan SSID `VanBox`, adres `http://kutu.lan`. İç adlar (yollar, `kutu` paketi, nmcli bağlantı adı, depo klasörü) değişmez (R21).
- Renk kaynağı tek: `www/tokens.css` (kitteki `ui/tokens.css`'ten); açık/koyu tema, varsayılan sistem teması, kullanıcı seçimi `localStorage` (`vanbox:tema`); oyun sayfaları da aynı tokenları kullanır.
- Ana sayfa sırası (kit AGENT_PROMPT): uyarı (yalnız gerçek uyarı) → Filmler ve Diziler (birincil, `/jellyfin/`) → Rehberler (`/jellyfin/` — Jellyfin'de Rehberler rafı) → Bilgi (hızlı kartlar R22 + "Tüm arşivler" `/wiki/`) → Oyunlar (4 oyun, doğrudan oyun sayfalarına) → Kutu Durumu (gerçek veriler; null → "bilinmiyor") → Wi-Fi/adres.
- Üçle Patlat: `game/tiles.json` eşlemesiyle 6 kamp taşı SVG'si; sabit benzersiz ID; "Tek renk" seçeneği (localStorage) mono varyantlara geçirir; oyun mantığı (uclu-mantik.js) değişmez.
- Favicon/apple-touch-icon/manifest yolları `/marka/...`; service worker yok.
- Jellyfin: `/System/Configuration/branding` → `LoginDisclaimer` = "VanBox — Yolculukta bilgi ve eğlence hep yanında.", `CustomCss` VanBox renkleri (+ `/marka/logo-horizontal.svg` giriş ekranında); idempotent; sahte sunucuda test.
- R23: `icerik-indir.sh` varsayılan liste olarak betiğin yanındaki `config/icerik.conf`'u kullanır (yoksa `/opt/aile-kutusu/config/icerik.conf`).

- [ ] **Step 1: Failing testleri yaz/güncelle:** ana sayfa: başlıkta VanBox logosu ve slogan, bölüm sırası, tema düğmesi (tıklayınca `data-tema` değişir ve kalıcı), null durum alanları "bilinmiyor", R22 hızlı kartlar (yüklü kitaplara göre görünür/gizli, İngilizce alt yazısı), dış istek yok, 390×844 taşma yok, favicon/manifest bağlantıları geçerli dosyalara gider; Üçle Patlat: 6 farklı taş görseli, tek renk modu; Jellyfin marka çağrısı; kur.sh varsayılan SSID VanBox; icerik-indir.sh varsayılan liste; belgeler testleri (kullanim.md etiketleri yeni sayfada var).
- [ ] **Step 2:** Testler FAIL.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** `python3 -m pytest -q`, `node --test "tests/web/*.test.mjs"` PASS; açık/koyu, mobil/masaüstü ekran görüntüleri (ana sayfa + Üçle Patlat) alınır ve kitteki `ui/*.png` ile karşılaştırılır.
- [ ] **Step 5:** Commit: `"VanBox tasarımı"`

---

### Task 12: Çevrimdışı Türkiye haritası

*(Kullanıcı isteği, 2026-12-16; tasarım §10.)*

**Files:**
- Create: `kutu/harita.py`, `harita-indir.sh`, `www/harita/index.html`, `www/harita/harita.js`, `www/harita/harita.css`, `www/harita/kutuphane/` (gömülü maplibre-gl.js/.css, pmtiles.js, basemaps.js — sabit sürüm + lisans dosyaları), `www/harita/yazitipleri/` (Noto Sans PBF aralıkları), `www/harita/simgeler/` (Protomaps light/dark sprite), test verisi `tests/web/veri/kucuk.pmtiles` (küçük gerçek çıkarım)
- Modify: `kutu/durum.py` (`harita` alanı), `www/index.html` + `www/ana.js` (Harita kartı), `sistem/nginx/aile-kutusu.conf` (`location ^~ /harita/veri/ { alias /srv/kutu/harita/; }`), `kur.sh` (`/srv/kutu/harita` klasörü; özet), `ssd-hazirla.sh` (klasör), `README.md`, `docs/kullanim.md` (Harita + Organic Maps), `docs/pi-kontrol-listesi.md`, `NOTICE`
- Test: `tests/test_harita.py`, `tests/test_durum.py`, `tests/test_yapilandirma.py`, `tests/web/harita.test.mjs`, `tests/web/ana-sayfa.test.mjs`, `tests/test_belgeler.py`

**Interfaces:**
- `kutu/harita.py`:
  - Sabitler: `PMTILES_SURUM = "1.31.2"`, `KUTU = (25.6, 35.8, 44.9, 42.2)`, `YAPIM_LISTESI = "https://build-metadata.protomaps.dev/builds.json"`, `YAPIM_TABANI = "https://build.protomaps.com/"`, `YEDEK_GB = 5`.
  - `def en_yeni_yapim(liste_json: str) -> str` (ör. `"20261215.pmtiles"`; anahtar adına göre en yeni).
  - `def pmtiles_ikilisi(hedef_klasor: Path, ...) -> Path` — yoksa GitHub sürüm arşivini (`go-pmtiles_<sürüm>_Linux_arm64.tar.gz`, makine mimarisine göre `x86_64` de) ve `checksums.txt`'yi indirir, SHA-256 doğrular, açar; varsa yeniden indirmez.
  - `def cikar(pmtiles: Path, kaynak_url: str, hedef: Path) -> None` — `pmtiles extract <url> <hedef>.part --bbox=…` (+ `--download-threads` makul), ardından `pmtiles verify`, başarılıysa `os.replace`; hata → `.part` silinir, `HaritaHatasi`.
  - `def calistir(a: Ayarlar, zorla: bool = False) -> int` — disk bağlı değilse 2; `bilgi.json`'daki yapım en yeniyle aynıysa (ve `zorla` değilse) 0 "güncel"; boş yer < tahmini boyut (dry-run çıktısından ya da 2 GB) + YEDEK_GB ise 1; başarıda `bilgi.json` = `{"yapim": ..., "tarih": "YYYY-MM-DD", "boyut": bayt}`; Türkçe ilerleme satırları.
  - `main()`: `python3 -m kutu.harita indir [--zorla]`.
- `harita-indir.sh`: root kontrolü (`${KUR_TEST_EUID:-$EUID}`), tmux önerisi, `exec python3 -m kutu.harita indir "$@"`.
- `Ayarlar.harita` → `kok / "harita"`.
- durum.json: `"harita": {"var": bool, "tarih": str|null}` (`turkiye.pmtiles` varlığı + `bilgi.json`).
- Ana sayfa: `harita.var` ise Bilgi bölümünde "Harita – Türkiye" kartı (`/harita/`), kit tarzında 24 px harita simgesi; yoksa gizli.
- `/harita/` sayfası: VanBox başlığı + "← Ana sayfa", tema (açık/koyu) `vanbox:tema` ile, MapLibre + pmtiles protokolü, kaynak `/harita/veri/turkiye.pmtiles`, stil `@protomaps/basemaps` ile `lang: "tr"`, glyphs `/harita/yazitipleri/{fontstack}/{range}.pbf`, sprite `/harita/simgeler/<light|dark>`; başlangıç görünümü Türkiye; yakınlaştırma düğmeleri ve ölçek; atıf "© OpenStreetMap katkıda bulunanlar · Protomaps"; dosya yoksa "Harita henüz indirilmedi" mesajı; konum düğmesi yok, küçük not "Konum için telefonda Organic Maps kullanın"; dış istek yok.

- [ ] **Step 1: Failing testler:** `en_yeni_yapim`; `pmtiles_ikilisi` (sahte sunucu, sağlama uyuşmazlığında hata); `cikar` (sahte `pmtiles` betiği: başarılı → dosya yerinde, verify başarısız → `.part` yok ve hata); `calistir` (disk yok 2, güncel 0, yer yetersiz 1, başarıda bilgi.json); durum `harita` alanı; nginx `^~ /harita/veri/` + `nginx -t`; ana sayfa kartı görünür/gizli; harita sayfası küçük test dosyasıyla yüklenir (canvas çizilir, konsol hatası yok, dış istek yok, atıf metni görünür), dosya yokken mesaj; belgeler (README'de `sudo ./harita-indir.sh`, kullanım kılavuzunda Organic Maps).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** `pytest -q`, `node --test "tests/web/*.test.mjs"` PASS; harita sayfasının mobil ekran görüntüsü (açık + koyu).
- [ ] **Step 5:** Commit: `"Çevrimdışı Türkiye haritası"`

---

## Plan dışı (uygulama sonunda kullanıcıyla)

- Depoyu Pi'ye aktarma yolu (kullanıcının GitHub deposu ya da `.tar.gz`).
- Gerçek Pi üzerinde `docs/pi-kontrol-listesi.md` ile birlikte doğrulama.
