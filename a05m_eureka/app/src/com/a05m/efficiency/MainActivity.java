package com.a05m.efficiency;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import java.io.BufferedReader;
import java.io.DataOutputStream;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * A05m Efficiency+ Manager (Eureka-inspired, 100% MT6768-native).
 * Features 8 Eureka-style MT6768 frequency presets, full custom CPU/GPU controls,
 * and automatic Overclock / High-Heat safety warning dialogs. SELinux Enforcing safe.
 */
public class MainActivity extends Activity {

    private static final String CONF_DIR = "/data/adb/a05m_eureka";
    private static final String CONF_FILE = CONF_DIR + "/eureka_a05m.conf";
    private static final String APPLY_BIN = CONF_DIR + "/a05m_eureka_apply.sh";

    private TextView tvStatus;
    private Spinner spLittleGov, spLittleMin, spLittleMax;
    private Spinner spBigGov, spBigMin, spBigMax;
    private Spinner spGpuOpp, spIoSched, spTcpCong, spCharging;
    private Switch swGedBoost, swTouchBoost;
    private final List<String> gpuOppIndices = new ArrayList<>();
    private final List<Integer> gpuOppMhz = new ArrayList<>();
    private double lastBattTempC = 0.0;
    private final Handler uiHandler = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.parseColor("#0F1218"));

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(34, 46, 34, 64);
        scroll.addView(root);

        // Header
        TextView title = new TextView(this);
        title.setText("A05m Efficiency+ Manager");
        title.setTextColor(Color.WHITE);
        title.setTextSize(22);
        title.setTypeface(null, Typeface.BOLD);
        root.addView(title);

        TextView sub = new TextView(this);
        sub.setText("Eureka-Inspired MT6768 • 8 Presets • Safe OC Guard • SELinux Enforcing");
        sub.setTextColor(Color.parseColor("#8FA3BF"));
        sub.setTextSize(12);
        sub.setPadding(0, 4, 0, 22);
        root.addView(sub);

        // 1. Live Status Card
        LinearLayout statusCard = makeCard(root, "Live Hardware Status");
        tvStatus = new TextView(this);
        tvStatus.setTextColor(Color.parseColor("#DCE6F5"));
        tvStatus.setTextSize(12.5f);
        tvStatus.setTypeface(Typeface.MONOSPACE);
        tvStatus.setText("Loading MT6768 telemetry...");
        statusCard.addView(tvStatus);

        Button btnRefresh = makeButton("Refresh Telemetry", "#243044");
        btnRefresh.setOnClickListener(v -> refreshAll());
        statusCard.addView(btnRefresh);

        // 2. 8 Eureka-Style MT6768 Presets Card
        LinearLayout presetCard = makeCard(root, "MT6768 Frequency Presets (Eureka Style)");

        addPresetButton(presetCard,
                "1. Stock MT6768 (Balanced)",
                "BIG: 850–2000 MHz | LITTLE: 500–1800 MHz | GPU: 299–1000 MHz",
                "#25528A", false,
                "stock_balanced", "schedutil", "500000", "1800000", "schedutil", "850000", "2000000",
                "-1", "1000000", "1", "mq-deadline", "bbr", "1", "normal");

        addPresetButton(presetCard,
                "2. Stability V1 (Daily Cool)",
                "BIG: 850–1850 MHz | LITTLE: 500–1625 MHz | GPU: 299–900 MHz",
                "#1E6070", false,
                "stability_v1", "schedutil", "500000", "1625000", "schedutil", "850000", "1850000",
                "-1", "900000", "1", "mq-deadline", "bbr", "1", "normal");

        addPresetButton(presetCard,
                "3. Stability V2 (Low Heat)",
                "BIG: 850–1710 MHz | LITTLE: 500–1500 MHz | GPU: 299–823 MHz | Cool Charge",
                "#1D5A52", false,
                "stability_v2", "schedutil", "500000", "1500000", "schedutil", "850000", "1710000",
                "-1", "823000", "0", "kyber", "bbr", "1", "cool");

        addPresetButton(presetCard,
                "4. Eco / Battery Saver",
                "BIG: 850–1532 MHz | LITTLE: 500–1375 MHz | GPU: 299–743 MHz",
                "#1F5E3B", false,
                "eco_battery", "schedutil", "500000", "1375000", "schedutil", "850000", "1532000",
                "-1", "743000", "0", "kyber", "bbr", "0", "cool");

        addPresetButton(presetCard,
                "5. Ultra Battery (Underclocked)",
                "BIG: 850–1295 MHz | LITTLE: 500–1175 MHz | GPU: 299–611 MHz",
                "#18472C", false,
                "ultra_battery", "powersave", "500000", "1175000", "powersave", "850000", "1295000",
                "-1", "611000", "0", "kyber", "bbr", "0", "cool");

        addPresetButton(presetCard,
                "6. Smooth UI (Zero-Lag Daily)",
                "BIG: 998–2000 MHz | LITTLE: 774–1800 MHz | GPU: 299–1000 MHz",
                "#434C8A", false,
                "smooth_ui", "schedutil", "774000", "1800000", "schedutil", "998000", "2000000",
                "-1", "1000000", "1", "mq-deadline", "bbr", "1", "normal");

        addPresetButton(presetCard,
                "7. Performance (High Power ⚠️)",
                "BIG: 1176–2000 MHz | LITTLE: 999–1800 MHz | GPU: up to 1100 MHz",
                "#8A4B1A", true,
                "performance", "schedutil", "999000", "1800000", "schedutil", "1176000", "2000000",
                "-1", "1100000", "1", "mq-deadline", "bbr", "1", "normal");

        addPresetButton(presetCard,
                "8. Gaming Max (OC / High Heat ⚠️)",
                "BIG: 1295–2000 MHz | LITTLE: 1100–1800 MHz | GPU: up to 1175 MHz | Perf Gov",
                "#8A1F32", true,
                "gaming_oc", "performance", "1100000", "1800000", "performance", "1295000", "2000000",
                "-1", "1175000", "1", "mq-deadline", "bbr", "1", "normal");

        // 3. Custom CPU Control Card
        LinearLayout cpuCard = makeCard(root, "Custom CPU Control (MT6768 LITTLE + BIG)");
        spLittleGov = addSpinner(cpuCard, "LITTLE Cluster Governor (policy0)");
        spLittleMin = addSpinner(cpuCard, "LITTLE Min Frequency (KHz)");
        spLittleMax = addSpinner(cpuCard, "LITTLE Max Frequency (KHz)");
        spBigGov = addSpinner(cpuCard, "BIG Cluster Governor (policy6)");
        spBigMin = addSpinner(cpuCard, "BIG Min Frequency (KHz)");
        spBigMax = addSpinner(cpuCard, "BIG Max Frequency (KHz)");

        // 4. Custom GPU Control Card
        LinearLayout gpuCard = makeCard(root, "Custom GPU Control (Mali-G52 MC2 / gpufreqv2)");
        spGpuOpp = addSpinner(gpuCard, "GPU Frequency Target (Auto or Fixed OPP — >1000 MHz warns)");
        swGedBoost = addSwitch(gpuCard, "MTK GED GPU Boost");

        // 5. I/O, Network, Charging & Touch Card
        LinearLayout sysCard = makeCard(root, "I/O, Network, Charging & Touch");
        spIoSched = addSpinner(sysCard, "eMMC I/O Scheduler (mmcblk0)");
        spTcpCong = addSpinner(sysCard, "TCP Congestion Control");
        spCharging = addSpinner(sysCard, "Charging Profile");
        setSpinnerItems(spCharging, Arrays.asList("normal", "cool", "bypass"));
        swTouchBoost = addSwitch(sysCard, "MTK Touch Boost");

        // 6. Actions Card
        LinearLayout actCard = makeCard(root, "Apply, Backup & Restore");
        Button btnApply = makeButton("Apply & Save Custom Settings", "#2B6CB0");
        btnApply.setOnClickListener(v -> confirmAndApplyCustom());
        actCard.addView(btnApply);

        LinearLayout bakRow = makeRow();
        Button btnBackup = makeButton("Backup Config", "#2D3748");
        btnBackup.setOnClickListener(v -> runRootAsync(
                APPLY_BIN + " backup", "Backed up to /sdcard/Download/a05m_eureka_backup.conf"));
        Button btnRestore = makeButton("Restore Config", "#2D3748");
        btnRestore.setOnClickListener(v -> runRootAsync(
                APPLY_BIN + " restore", "Config restored and applied!"));
        addWeighted(bakRow, btnBackup);
        addWeighted(bakRow, btnRestore);
        actCard.addView(bakRow);

        setContentView(scroll);
        refreshAll();
    }

    private void addPresetButton(
            LinearLayout parent, String title, String desc, String colorHex, boolean needsWarn,
            String name, String lGov, String lMin, String lMax,
            String bGov, String bMin, String bMax,
            String gpuIdx, String gpuUp, String ged,
            String io, String tcp, String tb, String chg) {

        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(Color.parseColor(colorHex));
        box.setPadding(24, 18, 24, 18);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 6, 0, 8);
        box.setLayoutParams(lp);

        TextView t = new TextView(this);
        t.setText(title);
        t.setTextColor(Color.WHITE);
        t.setTextSize(14);
        t.setTypeface(null, Typeface.BOLD);
        box.addView(t);

        TextView d = new TextView(this);
        d.setText(desc);
        d.setTextColor(Color.parseColor("#E2ECF8"));
        d.setTextSize(11.5f);
        d.setPadding(0, 4, 0, 0);
        box.addView(d);

        Runnable applyAction = () -> writeAndApply(
                name, lGov, lMin, lMax, bGov, bMin, bMax,
                gpuIdx, gpuUp, ged, io, tcp, tb, chg, "Preset applied: " + title);

        box.setOnClickListener(v -> {
            if (needsWarn || lastBattTempC >= 42.0) {
                showSafetyWarning(
                        "High Frequency / Overclock Warning",
                        "Selected preset (" + title + ") uses high CPU/GPU clocks"
                                + (lastBattTempC >= 42.0 ? " and battery is currently warm (" + String.format("%.1f", lastBattTempC) + " °C)" : "")
                                + ".\n\nThis may increase device temperature, battery drain, or cause instability on some chips.\n\nApply anyway?",
                        applyAction);
            } else {
                applyAction.run();
            }
        });
        parent.addView(box);
    }

    private void confirmAndApplyCustom() {
        String lGov = sel(spLittleGov, "schedutil");
        String lMin = sel(spLittleMin, "500000");
        String lMax = sel(spLittleMax, "1800000");
        String bGov = sel(spBigGov, "schedutil");
        String bMin = sel(spBigMin, "850000");
        String bMax = sel(spBigMax, "2000000");

        int gPos = spGpuOpp.getSelectedItemPosition();
        String gpuIdx = (gPos >= 0 && gPos < gpuOppIndices.size()) ? gpuOppIndices.get(gPos) : "-1";
        int gMhz = (gPos >= 0 && gPos < gpuOppMhz.size()) ? gpuOppMhz.get(gPos) : 1000;
        String gpuUp = gMhz > 0 ? String.valueOf(gMhz * 1000) : "1000000";

        String ged = swGedBoost.isChecked() ? "1" : "0";
        String io = sel(spIoSched, "mq-deadline");
        String tcp = sel(spTcpCong, "bbr");
        String chg = sel(spCharging, "normal");
        String tb = swTouchBoost.isChecked() ? "1" : "0";

        List<String> warnings = new ArrayList<>();
        if (gMhz > 1000) warnings.add("• GPU frequency > 1000 MHz (" + gMhz + " MHz OC)");
        if ("performance".equals(bGov) || "performance".equals(lGov)) warnings.add("• CPU 'performance' governor locks clocks high");
        try {
            if (Integer.parseInt(bMin) >= 1532000) warnings.add("• BIG CPU min frequency is very high (" + (Integer.parseInt(bMin) / 1000) + " MHz)");
            if (Integer.parseInt(lMin) > Integer.parseInt(lMax)) {
                Toast.makeText(this, "LITTLE Min cannot exceed LITTLE Max!", Toast.LENGTH_LONG).show();
                return;
            }
            if (Integer.parseInt(bMin) > Integer.parseInt(bMax)) {
                Toast.makeText(this, "BIG Min cannot exceed BIG Max!", Toast.LENGTH_LONG).show();
                return;
            }
        } catch (Exception ignored) {}
        if (lastBattTempC >= 42.0) warnings.add("• Battery temperature is currently " + String.format("%.1f", lastBattTempC) + " °C");

        Runnable applyAction = () -> writeAndApply(
                "custom", lGov, lMin, lMax, bGov, bMin, bMax,
                gpuIdx, gpuUp, ged, io, tcp, tb, chg, "Custom MT6768 settings applied & saved!");

        if (!warnings.isEmpty()) {
            StringBuilder msg = new StringBuilder("High stress / overclock detected:\n\n");
            for (String w : warnings) msg.append(w).append('\n');
            msg.append("\nExcessive heat, faster battery drain, or freezes may occur.\nApply anyway?");
            showSafetyWarning("Overclock / Safety Warning", msg.toString(), applyAction);
        } else {
            applyAction.run();
        }
    }

    private void showSafetyWarning(String title, String message, Runnable onConfirm) {
        new AlertDialog.Builder(this)
                .setTitle(title)
                .setMessage(message)
                .setPositiveButton("Apply Anyway", (d, w) -> onConfirm.run())
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void writeAndApply(
            String name, String lGov, String lMin, String lMax,
            String bGov, String bMin, String bMax,
            String gpuIdx, String gpuUp, String ged,
            String io, String tcp, String tb, String chg, String toastMsg) {

        String cmd = "mkdir -p " + CONF_DIR + " && cat << 'EOF' > " + CONF_FILE + "\n"
                + "PROFILE_NAME=\"" + name + "\"\n"
                + "CPU_LITTLE_GOV=\"" + lGov + "\"\n"
                + "CPU_LITTLE_MIN=\"" + lMin + "\"\n"
                + "CPU_LITTLE_MAX=\"" + lMax + "\"\n"
                + "CPU_BIG_GOV=\"" + bGov + "\"\n"
                + "CPU_BIG_MIN=\"" + bMin + "\"\n"
                + "CPU_BIG_MAX=\"" + bMax + "\"\n"
                + "GPU_OPP_FIX=\"" + gpuIdx + "\"\n"
                + "GPU_UPBOUND_FREQ=\"" + gpuUp + "\"\n"
                + "GPU_GED_BOOST=\"" + ged + "\"\n"
                + "VM_SWAPPINESS=\"100\"\n"
                + "VM_VFS_CACHE_PRESSURE=\"60\"\n"
                + "IO_SCHED=\"" + io + "\"\n"
                + "IO_READ_AHEAD_KB=\"128\"\n"
                + "TCP_CONG=\"" + tcp + "\"\n"
                + "TOUCH_BOOST=\"" + tb + "\"\n"
                + "CHARGING_MODE=\"" + chg + "\"\n"
                + "EOF\n"
                + "if [ -x " + APPLY_BIN + " ]; then " + APPLY_BIN + " apply; else "
                + "echo " + lGov + " > /sys/devices/system/cpu/cpufreq/policy0/scaling_governor; "
                + "echo " + lMin + " > /sys/devices/system/cpu/cpufreq/policy0/scaling_min_freq; "
                + "echo " + lMax + " > /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq; "
                + "echo " + bGov + " > /sys/devices/system/cpu/cpufreq/policy6/scaling_governor; "
                + "echo " + bMin + " > /sys/devices/system/cpu/cpufreq/policy6/scaling_min_freq; "
                + "echo " + bMax + " > /sys/devices/system/cpu/cpufreq/policy6/scaling_max_freq; "
                + "echo " + gpuIdx + " > /proc/gpufreqv2/fix_target_opp_index; "
                + "echo " + gpuUp + " > /sys/module/ged/parameters/gpu_cust_upbound_freq; "
                + "echo " + ged + " > /sys/module/ged/parameters/ged_boost_enable; "
                + "echo " + io + " > /sys/block/mmcblk0/queue/scheduler; "
                + "echo " + tcp + " > /proc/sys/net/ipv4/tcp_congestion_control; "
                + "echo " + tb + " > /proc/touch_boost; fi";

        runRootAsync(cmd, toastMsg);
    }

    private void refreshAll() {
        new Thread(() -> {
            String kernel = sh("uname -r");
            String lGov = sh("cat /sys/devices/system/cpu/cpufreq/policy0/scaling_governor");
            String lMin = sh("cat /sys/devices/system/cpu/cpufreq/policy0/scaling_min_freq");
            String lCur = sh("cat /sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq");
            String lMax = sh("cat /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq");
            String bGov = sh("cat /sys/devices/system/cpu/cpufreq/policy6/scaling_governor");
            String bMin = sh("cat /sys/devices/system/cpu/cpufreq/policy6/scaling_min_freq");
            String bCur = sh("cat /sys/devices/system/cpu/cpufreq/policy6/scaling_cur_freq");
            String bMax = sh("cat /sys/devices/system/cpu/cpufreq/policy6/scaling_max_freq");
            String gStat = sh("grep -m1 'GPU-OPP' /proc/gpufreqv2/gpufreq_status");
            String bTemp = sh("cat /sys/class/power_supply/battery/temp");
            String bVolt = sh("cat /sys/class/power_supply/battery/voltage_now");
            String bCurr = sh("cat /sys/class/power_supply/battery/current_now");
            String zram = sh("cat /sys/block/zram0/comp_algorithm");
            String ioCur = sh("cat /sys/block/mmcblk0/queue/scheduler");
            String tcpCur = sh("cat /proc/sys/net/ipv4/tcp_congestion_control");
            String gedCur = sh("cat /sys/module/ged/parameters/ged_boost_enable");
            String tbCur = sh("cat /proc/touch_boost");

            List<String> lGovs = splitWords(sh("cat /sys/devices/system/cpu/cpufreq/policy0/scaling_available_governors"));
            List<String> lFreqs = splitWords(sh("cat /sys/devices/system/cpu/cpufreq/policy0/scaling_available_frequencies"));
            List<String> bGovs = splitWords(sh("cat /sys/devices/system/cpu/cpufreq/policy6/scaling_available_governors"));
            List<String> bFreqs = splitWords(sh("cat /sys/devices/system/cpu/cpufreq/policy6/scaling_available_frequencies"));
            List<String> ioList = parseBracketList(ioCur);
            List<String> tcpList = splitWords(sh("cat /proc/sys/net/ipv4/tcp_available_congestion_control"));
            String gpuTable = sh("cat /proc/gpufreqv2/gpu_working_opp_table");

            List<String> gpuLabels = new ArrayList<>();
            List<String> gpuIdx = new ArrayList<>();
            List<Integer> gpuMhzList = new ArrayList<>();
            gpuLabels.add("Auto / Dynamic (-1)");
            gpuIdx.add("-1");
            gpuMhzList.add(1000);
            for (String line : gpuTable.split("\n")) {
                line = line.trim();
                if (line.startsWith("[") && line.contains("freq:")) {
                    try {
                        String idx = line.substring(1, line.indexOf(']')).trim();
                        int idxNum = Integer.parseInt(idx);
                        String after = line.substring(line.indexOf("freq:") + 5).trim();
                        String khz = after.split(",")[0].trim();
                        int mhz = Integer.parseInt(khz) / 1000;
                        String tag = mhz > 1000 ? " [OC ⚠️]" : "";
                        gpuLabels.add(mhz + " MHz (OPP " + idxNum + ")" + tag);
                        gpuIdx.add(String.valueOf(idxNum));
                        gpuMhzList.add(mhz);
                    } catch (Exception ignored) {}
                }
            }

            try { lastBattTempC = Integer.parseInt(bTemp.trim()) / 10.0; } catch (Exception ignored) {}
            String tempStr = formatTenths(bTemp) + " °C";
            String wattStr = formatWatts(bVolt, bCurr);
            String summary = "Kernel : " + kernel + "\n"
                    + "LITTLE : " + lGov + " (" + toMhz(lCur) + " | " + toMhz(lMin) + "–" + toMhz(lMax) + ")\n"
                    + "BIG    : " + bGov + " (" + toMhz(bCur) + " | " + toMhz(bMin) + "–" + toMhz(bMax) + ")\n"
                    + "GPU    : " + (gStat.isEmpty() ? "N/A" : gStat) + "\n"
                    + "Battery: " + tempStr + " | " + wattStr + "\n"
                    + "ZRAM   : " + zram + "\n"
                    + "I/O    : " + ioCur + " | TCP: " + tcpCur;

            uiHandler.post(() -> {
                tvStatus.setText(summary);
                setSpinnerItems(spLittleGov, lGovs, lGov);
                setSpinnerItems(spLittleMin, lFreqs, lMin);
                setSpinnerItems(spLittleMax, lFreqs, lMax);
                setSpinnerItems(spBigGov, bGovs, bGov);
                setSpinnerItems(spBigMin, bFreqs, bMin);
                setSpinnerItems(spBigMax, bFreqs, bMax);
                gpuOppIndices.clear();
                gpuOppIndices.addAll(gpuIdx);
                gpuOppMhz.clear();
                gpuOppMhz.addAll(gpuMhzList);
                setSpinnerItems(spGpuOpp, gpuLabels);
                setSpinnerItems(spIoSched, ioList, extractActiveBracket(ioCur));
                setSpinnerItems(spTcpCong, tcpList, tcpCur);
                swGedBoost.setChecked("1".equals(gedCur.trim()));
                swTouchBoost.setChecked("1".equals(tbCur.trim()));
            });
        }).start();
    }

    private void runRootAsync(String cmd, String toastMsg) {
        new Thread(() -> {
            sh(cmd);
            uiHandler.post(() -> {
                Toast.makeText(this, toastMsg, Toast.LENGTH_SHORT).show();
                refreshAll();
            });
        }).start();
    }

    private String sh(String command) {
        StringBuilder out = new StringBuilder();
        try {
            Process p = Runtime.getRuntime().exec("su");
            DataOutputStream os = new DataOutputStream(p.getOutputStream());
            os.writeBytes(command + "\nexit\n");
            os.flush();
            BufferedReader br = new BufferedReader(new InputStreamReader(p.getInputStream()));
            String line;
            while ((line = br.readLine()) != null) {
                if (out.length() > 0) out.append('\n');
                out.append(line);
            }
            p.waitFor();
        } catch (Exception e) {
            return "";
        }
        return out.toString().trim();
    }

    private LinearLayout makeCard(LinearLayout parent, String heading) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setBackgroundColor(Color.parseColor("#181D27"));
        card.setPadding(26, 22, 26, 22);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, 22);
        card.setLayoutParams(lp);

        TextView tv = new TextView(this);
        tv.setText(heading);
        tv.setTextColor(Color.parseColor("#7AB8FF"));
        tv.setTextSize(15);
        tv.setTypeface(null, Typeface.BOLD);
        tv.setPadding(0, 0, 0, 12);
        card.addView(tv);
        parent.addView(card);
        return card;
    }

    private Spinner addSpinner(LinearLayout card, String label) {
        TextView tv = new TextView(this);
        tv.setText(label);
        tv.setTextColor(Color.parseColor("#C7D3E3"));
        tv.setTextSize(12);
        tv.setPadding(0, 10, 0, 4);
        card.addView(tv);
        Spinner sp = new Spinner(this);
        card.addView(sp);
        return sp;
    }

    private Switch addSwitch(LinearLayout card, String label) {
        Switch sw = new Switch(this);
        sw.setText(label);
        sw.setTextColor(Color.WHITE);
        sw.setPadding(0, 14, 0, 8);
        card.addView(sw);
        return sw;
    }

    private Button makeButton(String text, String hexColor) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextColor(Color.WHITE);
        b.setBackgroundColor(Color.parseColor(hexColor));
        b.setAllCaps(false);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(6, 10, 6, 6);
        b.setLayoutParams(lp);
        return b;
    }

    private LinearLayout makeRow() {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER);
        return row;
    }

    private void addWeighted(LinearLayout row, View child) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(6, 8, 6, 8);
        child.setLayoutParams(lp);
        row.addView(child);
    }

    private void setSpinnerItems(Spinner sp, List<String> items) {
        setSpinnerItems(sp, items, null);
    }

    private void setSpinnerItems(Spinner sp, List<String> items, String selectVal) {
        if (items.isEmpty()) items = Arrays.asList("N/A");
        ArrayAdapter<String> ad = new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, items);
        sp.setAdapter(ad);
        if (selectVal != null) {
            int idx = items.indexOf(selectVal.trim());
            if (idx >= 0) sp.setSelection(idx);
        }
    }

    private String sel(Spinner sp, String fallback) {
        Object o = sp.getSelectedItem();
        if (o == null) return fallback;
        String s = o.toString().trim();
        return s.isEmpty() || "N/A".equals(s) ? fallback : s;
    }

    private List<String> splitWords(String s) {
        List<String> list = new ArrayList<>();
        for (String w : s.trim().split("\\s+")) {
            if (!w.isEmpty()) list.add(w);
        }
        return list;
    }

    private List<String> parseBracketList(String s) {
        List<String> list = new ArrayList<>();
        for (String w : s.trim().split("\\s+")) {
            w = w.replace("[", "").replace("]", "");
            if (!w.isEmpty()) list.add(w);
        }
        return list;
    }

    private String extractActiveBracket(String s) {
        int a = s.indexOf('[');
        int b = s.indexOf(']');
        return (a >= 0 && b > a) ? s.substring(a + 1, b) : "";
    }

    private String toMhz(String khz) {
        try { return (Integer.parseInt(khz.trim()) / 1000) + " MHz"; } catch (Exception e) { return "N/A"; }
    }

    private String formatTenths(String raw) {
        try { return String.format("%.1f", Integer.parseInt(raw.trim()) / 10.0); } catch (Exception e) { return "N/A"; }
    }

    private String formatWatts(String uv, String ua) {
        try {
            double v = Double.parseDouble(uv.trim()) / 1e6;
            double a = Math.abs(Double.parseDouble(ua.trim())) / 1e6;
            return String.format("%.2fV • %.0fmA • %.1fW", v, a * 1000.0, v * a);
        } catch (Exception e) {
            return "N/A";
        }
    }
}
