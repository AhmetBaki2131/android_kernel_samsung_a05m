#!/usr/bin/env python3
"""Restore only required, previously disabled a05m device modules at the pinned source."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
configs = root / "kernel/configs"
bzl = root / "kernel/kleaf/mgk_64.bzl"
source = bzl.read_text()
start = source.index("mtk_device_modules = [")
end = source.index("\n]", start)
block = source[start:end]
anchor = '    "drivers/misc/mediatek/mtprintk/mtk_printk_ctrl.ko",'
bootprof = '    "drivers/misc/mediatek/mtprof/bootprof.ko",'
if bootprof not in block:
    if block.count(anchor) != 1:
        raise SystemExit("Unexpected bootprof insertion anchor")
    block = block.replace(anchor, anchor + "\n" + bootprof)
for module in (
    "drivers/misc/mediatek/perf_common/mtk_perf_common.ko",
    "drivers/misc/mediatek/sched/cpufreq_sugov_ext.ko",
    "drivers/misc/mediatek/sched/scheduler.ko",
    "drivers/misc/mediatek/sched/mtk_core_ctl.ko",
    "drivers/misc/mediatek/task_turbo/task_turbo.ko",
):
    disabled = '#   "' + module + '",'
    enabled = '    "' + module + '",'
    if disabled in block:
        if block.count(disabled) != 1 or enabled in block:
            raise SystemExit("Unexpected duplicate declaration: " + module)
        block = block.replace(disabled, enabled)
    elif block.count(enabled) != 1:
        raise SystemExit("Missing device module declaration: " + module)
bzl.write_text(source[:start] + block + source[end:])

# The pinned build appends sign.config after external overlays. Preserve
# the existing requested signing setting rather than allowing that override.
sign = configs / "sign.config"
old = "# CONFIG_MODULE_SIG_ALL is not set"
new = "CONFIG_MODULE_SIG_ALL=y"
data = sign.read_text()
if data.strip() == old:
    sign.write_text(new + "\n")
elif data.strip() != new:
    raise SystemExit("Unexpected upstream sign.config")

options = (
    "CONFIG_CFI_CLANG=y",
    "CONFIG_SHADOW_CALL_STACK=y",
    "CONFIG_MODVERSIONS=y",
    "CONFIG_MODULE_SIG=y",
    "CONFIG_MODULE_SIG_PROTECT=y",
    "CONFIG_MODULE_SIG_ALL=y",
    "CONFIG_MTPROF=m",
    "CONFIG_MTK_SCHEDULER=m",
    "CONFIG_MTK_TASK_TURBO=m",
    "CONFIG_MTK_CPUFREQ_SUGOV_EXT=m",
    "CONFIG_MTK_PERF_COMMON=m",
)
(configs / "a05m-ci-protections.config").write_text("\n".join(options) + "\n")
print("Restored required module configurations and their additional core-control build output.")
