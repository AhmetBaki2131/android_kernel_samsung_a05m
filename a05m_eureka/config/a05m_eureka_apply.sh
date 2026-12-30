#!/system/bin/sh
# A05m Eureka-Inspired MT6768 Modular Kernel Config Engine
# Uses ONLY verified SM-A055F (MT6768) sysfs/proc paths. SELinux Enforcing safe.

CONF_DIR="${A05M_EUREKA_DIR:-/data/adb/a05m_eureka}"
CONF_FILE="$CONF_DIR/eureka_a05m.conf"
PROFILES_DIR="$CONF_DIR/profiles"
DEFAULT_BACKUP="/sdcard/Download/a05m_eureka_backup.conf"
DRY_RUN=0

log() { echo "[a05m-eureka] $*"; }

w() {
    VAL="$1"
    NODE="$2"
    if [ "$DRY_RUN" = "1" ]; then
        log "DRY-RUN: '$VAL' -> $NODE"
        return 0
    fi
    if [ -e "$NODE" ]; then
        echo "$VAL" > "$NODE" 2>/dev/null || log "WARN: failed writing '$VAL' to $NODE"
    fi
}

apply_config() {
    CFG="$1"
    [ -f "$CFG" ] || { log "ERROR: config not found: $CFG"; return 1; }
    # shellcheck disable=SC1090
    . "$CFG"

    log "Applying profile=${PROFILE_NAME:-custom} (dry_run=$DRY_RUN)"

    # 1. CPU LITTLE (policy0: 500-1800 MHz) & BIG (policy6: 850-2000 MHz)
    [ -n "$CPU_LITTLE_GOV" ] && w "$CPU_LITTLE_GOV" /sys/devices/system/cpu/cpufreq/policy0/scaling_governor
    [ -n "$CPU_LITTLE_MIN" ] && w "$CPU_LITTLE_MIN" /sys/devices/system/cpu/cpufreq/policy0/scaling_min_freq
    [ -n "$CPU_LITTLE_MAX" ] && w "$CPU_LITTLE_MAX" /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq
    [ -n "$CPU_BIG_GOV" ]    && w "$CPU_BIG_GOV"    /sys/devices/system/cpu/cpufreq/policy6/scaling_governor
    [ -n "$CPU_BIG_MIN" ]    && w "$CPU_BIG_MIN"    /sys/devices/system/cpu/cpufreq/policy6/scaling_min_freq
    [ -n "$CPU_BIG_MAX" ]    && w "$CPU_BIG_MAX"    /sys/devices/system/cpu/cpufreq/policy6/scaling_max_freq

    # 2. GPU (MT6768 gpufreqv2 + GED)
    [ -n "$GPU_OPP_FIX" ]      && w "$GPU_OPP_FIX"      /proc/gpufreqv2/fix_target_opp_index
    [ -n "$GPU_UPBOUND_FREQ" ] && w "$GPU_UPBOUND_FREQ" /sys/module/ged/parameters/gpu_cust_upbound_freq
    [ -n "$GPU_GED_BOOST" ]    && w "$GPU_GED_BOOST"    /sys/module/ged/parameters/ged_boost_enable
    [ -n "$GPU_GED_BOOST" ]    && w "$GPU_GED_BOOST"    /sys/module/ged/parameters/boost_gpu_enable

    # 3. RAM / VM (ZRAM algo only changes before mkswap; VM tunables apply live)
    [ -n "$VM_SWAPPINESS" ]         && w "$VM_SWAPPINESS"         /proc/sys/vm/swappiness
    [ -n "$VM_VFS_CACHE_PRESSURE" ] && w "$VM_VFS_CACHE_PRESSURE" /proc/sys/vm/vfs_cache_pressure
    w 0  /proc/sys/vm/page-cluster
    w 20 /proc/sys/vm/watermark_scale_factor

    # 4. Block I/O (eMMC mmcblk0)
    [ -n "$IO_SCHED" ]         && w "$IO_SCHED"         /sys/block/mmcblk0/queue/scheduler
    [ -n "$IO_READ_AHEAD_KB" ] && w "$IO_READ_AHEAD_KB" /sys/block/mmcblk0/queue/read_ahead_kb
    w 2 /sys/block/mmcblk0/queue/rq_affinity
    w 0 /sys/block/mmcblk0/queue/iostats

    # 5. TCP Congestion Control
    [ -n "$TCP_CONG" ] && w "$TCP_CONG" /proc/sys/net/ipv4/tcp_congestion_control

    # 6. MTK Touch Boost
    [ -n "$TOUCH_BOOST" ] && w "$TOUCH_BOOST" /proc/touch_boost

    # 7. Safe Charging Modes (never disables hardware thermal/PMIC protections)
    case "${CHARGING_MODE:-normal}" in
        cool)
            w 1 /sys/class/power_supply/hv_disable/online
            w 0 /sys/class/power_supply/battery/batt_slate_mode
            ;;
        bypass)
            w 1 /sys/class/power_supply/battery/batt_slate_mode
            ;;
        *)
            w 0 /sys/class/power_supply/hv_disable/online
            w 0 /sys/class/power_supply/battery/batt_slate_mode
            ;;
    esac

    log "Done."
}

show_status() {
    echo "=== A05m Eureka MT6768 Live Status ==="
    echo "Kernel: $(uname -r)"
    echo "CPU LITTLE: gov=$(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_governor 2>/dev/null) min=$(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_min_freq 2>/dev/null) max=$(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq 2>/dev/null)"
    echo "CPU BIG:    gov=$(cat /sys/devices/system/cpu/cpufreq/policy6/scaling_governor 2>/dev/null) min=$(cat /sys/devices/system/cpu/cpufreq/policy6/scaling_min_freq 2>/dev/null) max=$(cat /sys/devices/system/cpu/cpufreq/policy6/scaling_max_freq 2>/dev/null)"
    echo "GPU GED:    upbound=$(cat /sys/module/ged/parameters/gpu_cust_upbound_freq 2>/dev/null) boost=$(cat /sys/module/ged/parameters/ged_boost_enable 2>/dev/null)"
    echo "ZRAM/VM:    algo=$(cat /sys/block/zram0/comp_algorithm 2>/dev/null) swappiness=$(cat /proc/sys/vm/swappiness 2>/dev/null)"
    echo "IO/TCP:     io=$(cat /sys/block/mmcblk0/queue/scheduler 2>/dev/null) tcp=$(cat /proc/sys/net/ipv4/tcp_congestion_control 2>/dev/null)"
    echo "Battery:    temp=$(cat /sys/class/power_supply/battery/temp 2>/dev/null) volt=$(cat /sys/class/power_supply/battery/voltage_now 2>/dev/null) curr=$(cat /sys/class/power_supply/battery/current_now 2>/dev/null)"
}

backup_config() {
    DEST="${1:-$DEFAULT_BACKUP}"
    [ -f "$CONF_FILE" ] || { log "ERROR: no active config at $CONF_FILE"; return 1; }
    mkdir -p "$(dirname "$DEST")" 2>/dev/null || true
    cp -f "$CONF_FILE" "$DEST" && log "Backed up config to $DEST"
}

restore_config() {
    SRC="${1:-$DEFAULT_BACKUP}"
    [ -f "$SRC" ] || { log "ERROR: backup not found at $SRC"; return 1; }
    mkdir -p "$CONF_DIR" 2>/dev/null || true
    cp -f "$SRC" "$CONF_FILE" && log "Restored config from $SRC"
    apply_config "$CONF_FILE"
}

# CLI parser
CMD="${1:-apply}"
shift 2>/dev/null || true
for arg in "$@"; do
    [ "$arg" = "--dry-run" ] && DRY_RUN=1
done

case "$CMD" in
    --apply|apply)
        PROF="$1"
        if [ -n "$PROF" ] && [ "$PROF" != "--dry-run" ] && [ -f "$PROFILES_DIR/${PROF}.conf" ]; then
            mkdir -p "$CONF_DIR" 2>/dev/null || true
            cp -f "$PROFILES_DIR/${PROF}.conf" "$CONF_FILE"
            apply_config "$CONF_FILE"
        elif [ -f "$CONF_FILE" ]; then
            apply_config "$CONF_FILE"
        elif [ -f "$PROFILES_DIR/balanced.conf" ]; then
            apply_config "$PROFILES_DIR/balanced.conf"
        else
            log "ERROR: no config or profile found."
            exit 1
        fi
        ;;
    --status|status)   show_status ;;
    --backup|backup)   backup_config "$1" ;;
    --restore|restore) restore_config "$1" ;;
    *)
        echo "Usage: $0 {apply [battery|balanced|performance|gaming]|status|backup [file]|restore [file]} [--dry-run]"
        exit 1
        ;;
esac
