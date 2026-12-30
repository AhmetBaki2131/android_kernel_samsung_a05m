# Eureka vs. MT6768 (Galaxy A05 / a05m) Feature Compatibility Report

**Device:** Samsung Galaxy A05 (`SM-A055F/DS`, `a05m`)
**SoC / GPU:** MediaTek Helio G85 (MT6768) / ARM Mali-G52 MC2
**RAM:** 4 GB | **SELinux:** Enforcing | **Root:** SukiSU Nova 35000 + SUSFS v2.3.0 + KPM
**Verified against:** Live `SM-A055F` sysfs/proc + `AhmetBaki2131/android_kernel_samsung_a05m` (`6.6.162`/`main`) + `rsuntk/android_kernel_samsung_a05m-device_modules`

---

## 15-Feature Compatibility Matrix

| # | Requested Feature | Status | MT6768 Reality & Verified Interfaces |
|---|---|---|---|
| 1 | Multiple DTB/DTBO profiles | ⚠️ Partial | `mt6769v-a05m_common.dtsi` & `mt6769v_a05m_eur_open_00.dts` exist in `device_modules`. Unlike Exynos, GPU OPPs live in `gpufreq_mt6768.h` (`vendor_dlkm`), not DTB. |
| 2 | Selectable kernel configurations | ✅ Supported | Modular `/data/adb/a05m_eureka/eureka_a05m.conf` + GitHub Actions `workflow_dispatch` toggles (`ThinLTO`, `KSU`, `SUSFS`, `gpu_max_mhz`). |
| 3 | CPU frequency & governor customization | ✅ Supported | Verified `/sys/devices/system/cpu/cpufreq/policy0` (LITTLE 6×500–1800 MHz) & `policy6` (BIG 2×850–2000 MHz). Governors: `sugov_ext`, `schedutil`, `conservative`, `powersave`, `performance`, plus `ondemand`/`userspace` in 6.6.165. |
| 4 | GPU frequency & power management | ✅ Supported | Verified `/proc/gpufreqv2/gpu_working_opp_table` (32 OPPs, 299–1000 MHz stock), `/proc/gpufreqv2/fix_target_opp_index`, `/sys/module/ged/parameters/` (`gpu_cust_upbound_freq`, `gpu_cust_boost_freq`, `gpu_bottom_freq`, `ged_boost_enable`, `boost_gpu_enable`, `gpu_dvfs_enable`). Optional safe build-time OPP step up to `1100 MHz` (`1175 MHz` experimental). |
| 5 | RAM & memory optimization | ✅ Supported | Verified `/sys/block/zram0/comp_algorithm` (`zstd`, `lz4`, `lzo-rle`, `lzo`), `/proc/sys/vm/*` (`swappiness`, `vfs_cache_pressure`, `dirty_ratio`, `dirty_background_ratio`, `page-cluster`, `watermark_scale_factor`), `/sys/class/devfreq/mtk-dvfsrc-devfreq`. |
| 6 | Multiple I/O scheduler options | ✅ Supported | Verified `/sys/block/mmcblk0/queue/scheduler`: `none`, `mq-deadline`, `kyber`, `bfq`, `ssg` + `read_ahead_kb`, `nr_requests`, `rq_affinity`, `iostats`. |
| 7 | Thermal management profiles | ✅ Supported (Safe) | Verified thermal zones (`mtktsAP`, `mtktsbattery`, `mt6358tsbuck1/2/3`, `mtktsdctm`). Hardware thermal protection is **never disabled**; profiles safely tune CPU/GPU frequency ceilings & GED boost behavior. |
| 8 | Charging & battery profiles | ✅ Supported (Safe) | Verified `/sys/class/power_supply/battery/` (`batt_slate_mode`, `store_mode`, `charging_type`, `hv_charger_status`, `temp`, `voltage_now`, `current_now`) & `/sys/class/power_supply/hv_disable`. Supports Normal (stock), Cool 5V (`hv_disable`), and Bypass/Gaming (`batt_slate_mode`). No unsafe PMIC/voltage limit bypasses. |
| 9 | Display & touch options | ⚠️ Partial | Verified `/proc/touch_boost` (MTK touch boost toggle), `/sys/class/sec/tsp/cmd`, `/sys/class/leds/lcd-backlight`. **Not supported:** Exynos `KCAL` RGB color calibration does not exist on MT6768 IPS (`n28_icnl9916c`). |
| 10 | Kernel boot parameters | ⚠️ Partial | Boot cmdline is fixed in `boot.img` header (via `mkbootimg`/AnyKernel3); runtime sysctl/module params are applied cleanly at boot via `a05m_eureka_apply.sh`. |
| 11 | SukiSU Nova integration | ✅ Supported | SukiSU Nova 35000 + KPM + SUSFS v2.3.0 verified in `drivers/kernelsu` & `fs/susfs.c`. |
| 12 | Advanced boot configuration | ✅ Supported | `service.d` / post-fs-data script applies saved profile + custom overrides safely after `sys.boot_completed=1`, preserving SELinux Enforcing. |
| 13 | Performance / Balanced / Battery / Gaming profiles | ✅ Supported | 4 verified MT6768 profiles (`battery`, `balanced`, `performance`, `gaming`) tuning CPU, GPU GED, ZRAM, VM, I/O, TCP, Touch Boost, and Charging mode. |
| 14 | Interactive customizable installer | ✅ Supported | Eureka-inspired Volume-Key interactive TWRP/OrangeFox installer (`update-binary`) with safe non-interactive default fallback. |
| 15 | Configuration backup & restore | ✅ Supported | Built into `a05m_eureka_apply.sh` (`--backup`, `--restore`) saving/restoring `/data/adb/a05m_eureka/eureka_a05m.conf` and `/sdcard/Download/a05m_eureka_backup.conf`. |

---

## Explicitly Excluded (Exynos-Only or Unsafe)
- **Exynos `KCAL` / `HMP` / `Exynos DVFS` / `sweep2wake`:** Hardware does not exist on MT6768.
- **Hardcoded `-200 mV` CPU undervolt:** Causes immediate bootloop/instability on MT6768; excluded to guarantee boot stability.
- **Disabling thermal zones or PMIC charging safety limits:** Excluded for hardware/battery safety.
