# obilisim fork: merkezi ortak beyin

Bu dal (`obilisim`), avenoxbeyin'i birden çok bilgisayar ve sunucu ajanının (Claude Code,
Codex, Hermes Agent) **tek bir kasayı** ortak kullanması için özelleştirir. Upstream `main`
dalı değiştirilmeden izlenir; fork değişiklikleri kodda `obilisim fork:` yorumuyla işaretlidir.

## Düzen

```
                 git.home.obilisim.com (Forgejo, homelab)
                     beyin/kasa  (private, main)
            ┌──────────────┼──────────────────┐
        bysPc (Windows)   Zenbook (Linux)    Hermes (LXC 1211)
        Claude x3, Codex  Claude Code        Hermes Agent eklentisi
```

- Her makine kasayı **klonlar** ve Beyin motorunu kendisi kurar (runtime/state makineye özeldir,
  bkz. [MULTI-MACHINE.md](MULTI-MACHINE.md)). Markdown notları, companion dosyaları ve
  receipt'ler git ile eşitlenir.
- Kimlik: Forgejo `beyin-bot` kullanıcısı, makine başına ayrı token (`desktop`, `zenbook`,
  `hermes`); token iptaliyle tek makine kesilir.

## Fork eklemeleri

### `devices --sync-once --commit`

Upstream `--sync-once` kirli çalışma ağacında durur. `--commit` önce yerel değişiklikleri
makine adıyla (`beyin@<cihaz>`, `BEYIN_DEVICE_NAME` ya da hostname) tek commit'e alır:

- `.gitignore`'a uyar; başlatıcı dosyalar (kök `*.py`, `node_modules/`, `__pycache__/`…),
  Yakala'nın yerel klasörleri, sembolik bağlar ve 20 MiB üstü dosyalar commit'e girmez,
  sonuçta `skipped` olarak listelenir.
- Rebase çakışırsa rebase **geri alınır** (`aborted: true`), yerel commit korunur, ağaç yarım
  kalmaz; sonraki tur yeniden dener. Elle çözüm adımları `recovery_steps` içindedir.
- `Last-Session.md`, `Journal.md`, `Kararlar.md` için `.gitattributes` `merge=union` kuralları
  iki makinenin aynı anda kart yazmasını çakışmasız birleştirir.

### `devices --apply --level computers --auto-git on`

Açıkken kanca `SessionStart`, `Stop`, `PreCompact`, `SessionEnd` olaylarında arka planda
`devices --sync-once --commit --push` başlatır (en sık 45 sn'de bir; oturum başı/sonu 5 sn).
Hiçbir kanca bu süreci beklemez; makine kilidi aynı anda iki turu engeller. Ayar state
klasöründeki `devices.json`'dadır (`auto_git`), vault'a yazılmaz.

Oturum dışındaki değişiklikler için her makinede ayrıca zamanlayıcı aynı komutu çağırır
(Linux: systemd user timer, Windows: Görev Zamanlayıcı, Hermes: script-only cron).

### `bridge --allow-home-root`

Upstream köprü ev klasörünü ve kasayı içeren klasörleri (ör. `Desktop\projects`) proje kökü olarak reddeder. Kişisel makinede her Claude/Codex
oturumunun (çoğu `~` içinde açılır) ortak beyni tanıması için bu bayrak ev klasörünü açıkça kabul
ettirir. Dosya sistemi kökü ve bağlama noktaları yine reddedilir; kasa içindeki oturumlar köprü
dışında kalır (kasanın kendi kancaları çalışır).

### `bridge --companion`

Upstream köprü bilerek yalnız kısa bir talimat verir, companion verisi taşımaz. `--companion`
SessionStart'ta kasa içi kancayla aynı derleyiciden kimlik açılışını (Core, Kurallar,
Last-Session, Threads, Journal) ekler; toplam bütçe istemcinin tam gösterdiği sınırın altında kalır
(Claude Code ~9000 karakter).

```sh
python3 beyin.py bridge --harness claude --project-root ~ --allow-home-root --companion --context-chars 4000 --install
```

### Sohbet izi: terminal Claude oturumları

Upstream `chat-trace` pilotu Claude Code terminal oturumlarını (`CLAUDE_CODE_ENTRYPOINT=cli`)
`CLAUDE_CODE_SESSION_ATTENDED=1` olsa bile saymaz. Fork, etkileşimli terminal oturumunu insan turu
sayar; `sdk-cli` ve `attended=0` yine sayılmaz. Böylece anlamlı sohbetlerin kısa özetleri
`knowledge/conversations/` altına girip bütün makinelerde aranabilir olur.

## Güncelleme

Upstream sürüm bildirimleri bu makinelerde kapalıdır (`preferences --update-notifications off`):
resmi paket fork dosyalarının üzerine yazar. Yeni upstream sürümü önce bu dala birleştirilir,
testler (`tests/obilisim_auto_git_test.py` + upstream devices/hook testleri) geçince her makinede
fork checkout'undan `scripts/install_v3.py --vault <kasa> --state <state> --version X.Y.Z` çalıştırılır.
