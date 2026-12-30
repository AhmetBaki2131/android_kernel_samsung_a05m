# A05m Eureka-Inspired Kernel & Config System — Kurulum ve Kurtarma Rehberi

**Cihaz:** Samsung Galaxy A05 (`SM-A055F/DS`, `a05m`) — MT6768 / Mali-G52 MC2 / 4 GB RAM
**Taban:** Linux `6.6.165` + SukiSU Nova 35000 + SUSFS v2.3.0 + KPM (SELinux Enforcing)

---

## 1. Kurulum Öncesi Yedekleme (Zorunlu)
1. TWRP / OrangeFox'a girin.
2. **Backup** menüsünden mevcut `boot`, `dtbo` ve `vendor_boot` bölümlerini SD karta yedekleyin.

## 2. Kurulum Adımları
1. GitHub Actions çıktısından (`a05m-6.6.165-efficiency-plus-full`) `Image.gz` + `dev-out/` (`dtb`/`dtbo`/modüller) dosyalarını alın.
2. İnteraktif ayar paketini (`A05m_Eureka_Config_Installer.zip`) TWRP / OrangeFox'tan flashlayın:
   - **Ses Açma (`+`) / Ses Kısma (`-`)** tuşlarıyla profil (`Balanced`, `Performance`, `Battery`, `Gaming`), şarj modu (`Normal` / `Cool 5V`), I/O scheduler (`mq-deadline` / `kyber`) ve Touch Boost seçimini yapın.
   - 12 saniye tuşa basılmazsa güvenli varsayılan (**Balanced**) otomatik seçilir.
3. Yeniden başlatın (`Reboot System`). Ayarlar açılış tamamlandıktan sonra `/data/adb/service.d/99_a05m_eureka.sh` üzerinden otomatik uygulanır.

## 3. Canlı Profil Değiştirme, Yedekleme ve Geri Yükleme
Termux (root / SukiSU Nova) üzerinden istediğiniz zaman:

```sh
# Canlı durum (CPU, GPU, ZRAM, IO, TCP, Batarya)
su -c '/data/adb/a05m_eureka/a05m_eureka_apply.sh status'

# Profil değiştir (battery | balanced | performance | gaming)
su -c '/data/adb/a05m_eureka/a05m_eureka_apply.sh apply balanced'

# Ayarları yedekle / geri yükle
su -c '/data/adb/a05m_eureka/a05m_eureka_apply.sh backup'
su -c '/data/adb/a05m_eureka/a05m_eureka_apply.sh restore'
```

## 4. Kurtarma (Bootloop veya Sorun Olursa)
- **Yalnızca ayar betiği sorun çıkarırsa:** TWRP dosya yöneticisinden `/data/adb/service.d/99_a05m_eureka.sh` dosyasını silip yeniden başlatın.
- **Kernel açılmazsa:** TWRP **Restore** menüsünden aldığınız `boot` (+ varsa `dtbo`) yedeğini geri yükleyin.
