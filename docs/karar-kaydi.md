# Karar kaydı (geliştirme sırasında verilen kararlar)

Bu dosya, uygulama sırasında kullanıcı adına verilen kararları ve ertelenen küçük iyileştirmeleri listeler.

## Kararlar
- Ruling R1: T4 default `yenile` is a module-level function `_jellyfin_yenile(a)` that lazily imports kutu.jellyfin and returns False on ImportError — keeps T4 independent of T6 order — cost if wrong: trivial.
- Ruling R2: T4 adds `def calistir(a: Ayarlar) -> int` (0 ok, 2 disk not mounted) used by main(); the test calls calistir — cost if wrong: trivial rename.
- Ruling R3: ssd-hazirla.sh also uses `${KUR_TEST_EUID:-$EUID}` for its root check — cost if wrong: none (test-only hook).
- Ruling R4 (F2): call `kiwix-manage <tmp> add <zim>` once per ZIM file (loop) — robust whatever the tool version accepts — cost: N short process launches.
- Ruling R5: fold three cheap minors into round 1 (IncompleteRead/HTTPException handling, left-anchor folder regex, one calistir happy-path test via local server) — they're load-bearing for the update path F1 touches.
- Ruling R6: fold cheap minors into round 1: stale *.kutu-tmp.* cleanup at scan start, write state only when changed, utf-8 surrogate-safe state writes.
- Ruling R7: fold minors into round 1: _temizle lone-surrogate crash, systemctl empty output → None, yuzde_dolu via statvfs (match df), shellcheck test skip when missing.
- Ruling R8 (F1, partly plan-mandated --url default): client never follows redirects (3xx → JellyfinHatasi); `kur` probes GET /System/Info/Public at --url, on 3xx/404 retries at --url+"/jellyfin" and uses whichever answers for all calls; sihirbazi_tamamla treats non-dict /System/Info/Public as error; _kur catches all expected errors → Turkish message, exit 1. kur.sh keeps passing http://127.0.0.1:8096 — cost if wrong: one extra probe request.
- Ruling R9: fold minors 1-4,6,7 into round 1 (admin filtered from aile list; key file via os.open 0o640; library path must exist else Turkish error; yukle ValueError inside try; KeyError message; unused imports).
- Ruling R10: web tests run with `node --test "tests/web/*.test.mjs"` (Node 22 does not expand a bare directory); plan text `node --test tests/web/` superseded — cost: none.
- Ruling R11: new file sistem/jellyfin/jellyfin.env (installed to /etc/aile-kutusu/jellyfin.env by kur.sh) + drop-in `EnvironmentFile=-/etc/aile-kutusu/jellyfin.env` after the package's (later wins) — cost: Task 9 must install it (carry).
- Ruling R12: fold minors: kiwix RestartSec=10 + StartLimitIntervalSec=0; samba fruit:nfs_aces=no, fruit:delete_empty_adfiles=yes, vfs objects catia fruit streams_xattr; tests assert 302s, Nice/IOSchedulingClass/CPUQuota, proxy_pass without URI.
- Ruling R13 (scope add, new Task 9b after Task 9): (a) icerik.conf adds video section: canadian-prepper_en_{bugoutconcepts,preppingfood,winterprepping} (videos/), urban-prepper_en_all (videos/), trueprepper.com_en_all (other/), ted_mul_{natural-disaster,water,health,food} (ted/), wikipedia_en_knots_maxi (wikipedia/), scoutwiki.org_en_all_maxi (other/) ≈ +22 GB; crashcourse_en_all (other/, 24.75 GB) as commented-out line; (b) third Jellyfin library "Rehberler" (collectionType homevideos) at /srv/kutu/rehberler with Samba share [Rehberler] — touches video.adaylar, jellyfin.kutuphaneleri_ayarla, samba conf, ssd-hazirla/kur.sh dirs, docs.
- Ruling R14 (new Task 9c): offline HTML5 games under www/oyunlar/ (vanilla JS, Turkish, touch-first, no external assets, localStorage best scores): Sudoku (generator w/ unique solution, 3 difficulty levels, notes, mistake highlight), "Üçle Patlat" — ORIGINAL match-3 (own name, own look: simple coloured shapes, no Candy Crush names/art/levels), Hafıza Kartları (memory pairs), Adam Asmaca (Turkish word list, Turkish alphabet). Homepage gets an "Oyunlar" section linking /oyunlar/. Pure game logic in separate modules unit-tested with node:test; Playwright smoke test per game.
- Ruling R15: fold minors into round 1: environ check doc (sudo cat | tr), journald volatile check doc, EvWiFi delete only after successful connect, /srv/kutu 1775, samba conf header comment, tmux/screen hint. Pi checklist adds "Mac/Windows Samba connect + smbd log no vfs errors" (covers ⚠️ samba-vfs-modules).
- Ruling R16: add JELLYFIN_LOG_DIR=/srv/kutu/jellyfin/gunluk to jellyfin.env in Task 9b (SD wear) + dir creation in kur.sh.
- Ruling R17: sudoku cells ~39.8 px < 44 px accepted — 9×44 > 390 px geometric limit; all other targets ≥44.
- Ruling R18: fold minors: avoid "Jellyfin" term in §6, "kuran kişiden kapatmasını isteyin", "uyarı kutusu", Wi-Fi password hint + back-to-homepage hint, README note that blank Jellyfin admin name skips Jellyfin setup.
- Ruling R19: plan's Task 4 stability rule superseded — use scanner first-seen time (gorulme) instead of file mtime — cost if wrong: one extra scan delay.
- Ruling R20: single fix wave = I1-I5 + minors: Rehberler in kur.sh summary & video help; README SMB over home LAN address; offline 2.4 GHz nmcli route; portrait min(w,h); probe-all-then-convert ordering; Samba password required on first install; Jellyfin admin required on first install; nginx access_log off; DIL 'mul'; kullanim §6 "prepared" note; `kutu.video yeniden-dene` to retry hata entries; pi-kontrol-listesi log reference.
- Ruling R21 (new Task 11 after fix wave): integrate kit — user-visible name → VanBox (UI, docs, default SSID, Jellyfin branding); internal names (paths /etc/aile-kutusu, /opt/aile-kutusu, python package kutu, nmcli con "AileKutusu", repo dir) unchanged to avoid churn — cost if wrong: a rename pass later.
- Ruling R22: Bilgi quick cards (Vikipedi–Türkçe, iFixit–Türkçe, Afet Rehberi, İlk Yardım) map by ZIM-name prefix to installed books (wikipedia_tr_all, ifixit_tr_all, zimgit-post-disaster_en|ready.gov_en_all, wikipedia_en_medicine|mdwiki_en_all); card hidden if not installed; non-Turkish shows "İngilizce" subtitle; "Tüm arşivler" → /wiki/.
- Final fix wave: commits 7d2dae9..b3d8a35 (I1-I5, M1-M9). Concern: icerik-indir.sh reads /opt copy of icerik.conf → Ruling R23: icerik-indir.sh defaults to the repo copy next to the script (carry into Task 11 as a small item).
- Ruling R24: fold minors: scope Jellyfin CSS to #loginPage; footer adds 10.42.0.1 fallback; README/checklist note that branding needs Jellyfin admin re-entry on re-install; nginx Cache-Control no-cache for .css/.js; manifest display "minimal-ui". Plan Global Constraints SSID text updated by controller (VanBox).

## Ertelenen küçük iyileştirmeler
- Task 2: minor (deferred): calistir only disk-guard tested; _al may raise IncompleteRead/HTTPException (not OSError); klasorden_bul regex not left-anchored; missing .sha256 accepted with warning only; stdout/stderr mix; curl exit 22 redundancy.
- Task 2: minor (deferred): missing .sha256 accepted with warning only; stdout/stderr mix; curl exit 22 redundancy.
- Task 3: minor (deferred): -c:s srt applied to all subs when any is mov_text (mixed PGS+mov_text fails → Task 4 marks hata); conftest ornek_video skips on any ffmpeg failure; real-file cover test doesn't assert akis_indeksi; relative path starting with '-'.
- Task 4: minor (deferred): ownership/mode copy untested; failed unlink after replace marks hata; yenile result ignored/silent; tara with missing kok raises (guarded by calistir); main untested.
- Task 5: minor (deferred): redundant monkeypatch in test_metin_cikis_kodu.
- Task 6: minor (deferred): argparse English usage/error text.
- Task 7: minor (deferred): stale warnings/cards stay after failed refresh (ana.js:79-85); fetch no timeout; href scheme not restricted; temp fixture not in try/finally; footer/Disk-bulunamadı untested; check bekleyen vs isleniyor semantics in video.py for "N video hazırlanıyor".
- Task 8: minor (deferred): /jellyfin prefix matches /jellyfinfoo (harmless).
- Task 9: minor (deferred): Wi-Fi PSK in nmcli argv; overlayfs root edge in ssd-hazirla; mktemp leftovers in /etc on failure.
- Task 9b: minor (deferred): kur.sh:582 closing line omits \\…\Rehberler; video.py:412 CLI help omits Rehberler; test_samba_rehberler duplicates test_samba_gecerli; no separate RED run captured.
- Task 9c: minor (deferred): uclu.js invalid-swap shake lacks oyunNo guard (restart race); reshuffle/game-over UI paths untested in Playwright; "type": "module" in package.json (note for final review).
- Task 10: minor (deferred): doc-drift test for warning table vs uyarilari_uret.
- Task 11: minor (deferred): Hafıza card faces hard-coded light; theme-color constant; logo-symbol.svg unused.
- Son incelemeden: smartctl değerini saatlik önbelleğe al; ayarlar.py KOK/CALISMA anahtarlarını sabit olarak belgele.

## Task 12 — Çevrimdışı Türkiye haritası (2026-12-16)
- Karar R25: dal tek görevden oluştuğu için görev incelemesi (tüm dal farkı üzerinde) son inceleme sayıldı; kullanıcıya görünen küçük iyileştirmeler tek rötuş turunda yapıldı (uyumsuz yapım mesajı, tarayıcı desteklemiyor mesajı, harita verisinde no-cache, ana sayfa ızgarası, çıktı akışı).
- Sapma: go-pmtiles sürümünde checksums.txt yok → arşiv SHA-256 değerleri mimari başına koda sabitlendi (sürüm yükseltilirse `PMTILES_SURUM` ve iki özet birlikte değişmeli).
- Sapma: build-metadata.protomaps.dev Python'un varsayılan User-Agent'ını reddediyor → `VanBox-harita/1.0` gönderiliyor.
- Sapma: MapLibre 6 yalnız ES modülü → `.mjs` dosyaları ve nginx'te `.mjs` için `text/javascript`.
- Ertelenen: /opt kopyası eskiyse harita-indir.sh İngilizce ModuleNotFound verir (icerik-indir.sh ile aynı); pmtiles.js sourceMappingURL yalnız geliştirici araçlarında 404; icerik.py "Disk bağlı değil" satırı stderr'e gidiyor (diğerleri stdout).

## Pi 3B sürümü (`pi3` dalı, 2026-12-17)
- Karar P1: Pi 5 varsayan mevcut testler pi5 profiliyle çalışmaya devam eder (iddialar değiştirilmedi).
- Karar R1: USB uyarı metni profile taşındı; Pi 3B'de "SSD yavaş bağlantıda. Başka bir USB portu ya da kablo deneyin." (Pi 3B'de mavi USB 3 port yok).
- Karar R2: donanım kodlayıcı için takılma bekçisi (çıktı 600 sn büyümezse durdurulur → yazılım kodlayıcıyla bir kez yeniden denenir), `-g 60`, iki kodlayıcı da başarısızsa iki hata birlikte saklanır; `uzun_suren` işareti Pi 5'te de görünür.
- Karar R4: belgelerin son düzeltme turu, dalın son incelemesi içinde yeniden incelendi.
- Karar R5 (son inceleme): `h264_v4l2m2m` için `-profile:v high` yerine `-profile:v 100` (aksi hâlde donanım kodlayıcı hiç çalışmıyordu); 64 bit sistem kontrolü; Pi 3'te Jellyfin ilk açılış beklemesi 600 sn; video işi bellek sıkışınca önce kapanır (`OOMScoreAdjust=500`), Pi 3'te çözme `-threads 2`; zram Jellyfin kurulmadan önce; yer rehberi ~140 GB arşiv / ~330 GB video; "2–4 kişi rahat, iyi koşulda 6".
- Ertelenen: ffprobe akış bit hızı "N/A" dizesi biçim yedeğini engeller (ffprobe genelde alanı vermez); takılma bekçisi yalnız dosya büyümesine bakar; sesi çok yüksek bit hızlı dosyalar yeniden kodlanıp yine sınırı aşabilir; systemd-zram-generator kurulamazsa kurulum durur; CM5 pi3 sayılır; zram hata testindeki gevşek iddia; ayarlar.py'de uzun satır.
