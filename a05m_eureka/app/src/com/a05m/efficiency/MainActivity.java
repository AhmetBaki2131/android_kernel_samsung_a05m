package com.a05m.efficiency;

import android.app.Activity;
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
 * Controls verified SM-A055F (MT6768) cpufreq, gpufreqv2, GED, VM, I/O, TCP,
 * Touch Boost, Safe Charging modes, and 1-tap profiles via root (SukiSU Nova).
 */
public class MainActivity extends Activity {

    private static final String CONF_DIR = "/data/adb/a05m_eureka";
    private static final String CONF_FILE = CONF_DIR + "/eureka_a05m.conf";
    private static final String APPLY_BIN = CONF_DIR + "/a05m_eureka_apply.sh";

    private TextView tvStatus;
    private Spinner spLittleGov, spLittleMax, spBigGov, spBigMax;
    private Spinner spGpuOpp, spIoSched, spTcpCong, spCharging;
    private Switch swGedBoost, swTouchBoost;
    private final List<String> gpuOppIndices = new ArrayList<>();
    private final Handler uiHandler = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.parseColor("#111318"));

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(36, 48, 36, 64);
        scroll.addView(root);

        // Header
        TextView title = new TextView(this);
        title.setText("A05m Efficiency+ Manager");
        title.setTextColor(Color.WHITE);
        title.setTextSize(22);
        title.setTypeface(null, Typeface.BOLD);
        root.addView(title);

        TextView sub = new TextView(this);
        sub.setText("Eureka-Inspired MT6768 Control • SukiSU Nova • SELinux Enforcing");
        sub.setTextColor(Color.parseColor("#8FA3BF"));
        sub.setTextSize(12);
        sub.setPadding(0, 4, 0, 24);
        root.addView(sub);

        // Live Status Card
        LinearLayout statusCard = makeCard(root, "Live Hardware Status");
        tvStatus = new TextView(this);
        tvStatus.setTextColor(Color.parseColor("#DCE6F5"));
        tvStatus.setTextSize(13);
        tvStatus.setTypeface(Typeface.MONOSPACE);
        tvStatus.setText("Loading MT6768 telemetry...");
        statusCard.addView(tvStatus);

        Button btnRefresh = makeButton("Refresh Telemetry", "#263248");
        btnRefresh.setOnClickListener(v -> refreshAll());
        statusCard.addView(btnRefresh);

        // 1-Tap Profiles Card
        LinearLayout profCard = makeCard(root, "1-Tap Profiles (Eureka Style)");
        LinearLayout row1 = makeRow();
        LinearLayout row2 = makeRow();
        addProfileBtn(row1, "Battery", "battery", "#1F5E3B");
        addProfileBtn(row1, "Balanced", "balanced", "#25528A");
        addProfileBtn(row2, "Performance", "performance", "#8A4B1A");
        addProfileBtn(row2, "Gaming", "gaming", "#8A1F32");
        profCard.addView(row1);
        profCard.addView(row2);

        // CPU Card
        LinearLayout cpuCard = makeCard(root, "CPU Control (MT6768 LITTLE + BIG)");
        spLittleGov = addSpinner(cpuCard, "LITTLE Cluster Governor (policy0)");
        spLittleMax = addSpinner(cpuCard, "LITTLE Max Frequency (KHz)");
        spBigGov = addSpinner(cpuCard, "BIG Cluster Governor (policy6)");
        spBigMax = addSpinner(cpuCard, "BIG Max Frequency (KHz)");

        // GPU Card
        LinearLayout gpuCard = makeCard(root, "GPU Control (Mali-G52 MC2 / gpufreqv2)");
        spGpuOpp = addSpinner(gpuCard, "GPU Frequency Target (Auto or Fixed OPP)");
        swGedBoost = addSwitch(gpuCard, "MTK GED GPU Boost");

        // I/O, Network, Charging & Touch Card
        LinearLayout sysCard = makeCard(root, "I/O, Network, Charging & Touch");
        spIoSched = addSpinner(sysCard, "eMMC I/O Scheduler (mmcblk0)");
        spTcpCong = addSpinner(sysCard, "TCP Congestion Control");
        spCharging = addSpinner(sysCard, "Charging Profile");
        setSpinnerItems(spCharging, Arrays.asList("normal", "cool", "bypass"));
        swTouchBoost = addSwitch(sysCard, "MTK Touch Boost");

        // Actions Card
        LinearLayout actCard = makeCard(root, "Apply, Backup & Restore");
        Button btnApply = makeButton("Apply & Save Custom Settings", "#2B6CB0");
        btnApply.setOnClickListener(v -> applyCustomSettings());
        actCard.addView(btnApply);

        LinearLayout bakRow = makeRow();
        Button btnBackup = makeButton("Backup Config", "#2D3748");
        btnBackup.setOnClickListener(v -> runRootAsync(
                APPLY_BIN + " backup", "Config backed up to /sdcard/Download/a05m_eureka_backup.conf"));
        Button btnRestore = makeButton("Restore Config", "#2D3748");
        btnRestore.setOnClickListener(v -> runRootAsync(
                APPLY_BIN + " restore", "Config restored and applied!"));
        addWeighted(bakRow, btnBackup);
        addWeighted(bakRow, btnRestore);
        actCard.addView(bakRow);

        setContentView(scroll);
        refreshAll();
    }

    private void refreshAll() {
        new Thread(() -> {
            String kernel = sh("uname -r");
            String lGov = sh("cat /sys/devices/system/cpu/cpufreq/policy0/scaling_governor");
            String lCur = sh("cat /sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq");
            String lMax = sh("cat /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq");
            String bGov = sh("cat /sys/devices/system/cpu/cpufreq/policy6/scaling_governor");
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
            gpuLabels.add("Auto / Dynamic (-1)");
            gpuIdx.add("-1");
            for (String line : gpuTable.split("\n")) {
                line = line.trim();
                if (line.startsWith("[") && line.contains("freq:")) {
                    try {
                        String idx = line.substring(1, line.indexOf(']')).trim();
                        int idxNum = Integer.parseInt(idx);
                        String after = line.substring(line.indexOf("freq:") + 5).trim();
                        String khz = after.split(",")[0].trim();
                        int mhz = Integer.parseInt(khz) / 1000;
                        gpuLabels.add(mhz + " MHz (OPP " + idxNum + ")");
                        gpuIdx.add(String.valueOf(idxNum));
                    } catch (Exception ignored) {}
                }
            }

            String tempStr = formatTenths(bTemp) + " °C";
            String wattStr = formatWatts(bVolt, bCurr);
            String summary = "Kernel : " + kernel + "\n"
                    + "LITTLE : " + lGov + " (" + toMhz(lCur) + " / max " + toMhz(lMax) + ")\n"
                    + "BIG    : " + bGov + " (" + toMhz(bCur) + " / max " + toMhz(bMax) + ")\n"
                    + "GPU    : " + (gStat.isEmpty() ? "N/A" : gStat) + "\n"
                    + "Battery: " + tempStr + " | " + wattStr + "\n"
                    + "ZRAM   : " + zram + "\n"
                    + "I/O    : " + ioCur + " | TCP: " + tcpCur;

            uiHandler.post(() -> {
                tvStatus.setText(summary);
                setSpinnerItems(spLittleGov, lGovs, lGov);
                setSpinnerItems(spLittleMax, lFreqs, lMax);
                setSpinnerItems(spBigGov, bGovs, bGov);
                setSpinnerItems(spBigMax, bFreqs, bMax);
                gpuOppIndices.clear();
                gpuOppIndices.addAll(gpuIdx);
                setSpinnerItems(spGpuOpp, gpuLabels);
                setSpinnerItems(spIoSched, ioList, extractActiveBracket(ioCur));
                setSpinnerItems(spTcpCong, tcpList, tcpCur);
                swGedBoost.setChecked("1".equals(gedCur.trim()));
                swTouchBoost.setChecked("1".equals(tbCur.trim()));
            });
        }).start();
    }

    private void applyCustomSettings() {
        String lGov = sel(spLittleGov, "schedutil");
        String lMax = sel(spLittleMax, "1800000");
        String bGov = sel(spBigGov, "schedutil");
        String bMax = sel(spBigMax, "2000000");
        int gPos = spGpuOpp.getSelectedItemPosition();
        String gpuIdx = (gPos >= 0 && gPos < gpuOppIndices.size()) ? gpuOppIndices.get(gPos) : "-1";
        String ged = swGedBoost.isChecked() ? "1" : "0";
        String io = sel(spIoSched, "mq-deadline");
        String tcp = sel(spTcpCong, "bbr");
        String chg = sel(spCharging, "normal");
        String tb = swTouchBoost.isChecked() ? "1" : "0";

        String cmd = "mkdir -p " + CONF_DIR + " && cat << 'EOF' > " + CONF_FILE + "\n"
                + "PROFILE_NAME=\"custom\"\n"
                + "CPU_LITTLE_GOV=\"" + lGov + "\"\n"
                + "CPU_LITTLE_MIN=\"500000\"\n"
                + "CPU_LITTLE_MAX=\"" + lMax + "\"\n"
                + "CPU_BIG_GOV=\"" + bGov + "\"\n"
                + "CPU_BIG_MIN=\"850000\"\n"
                + "CPU_BIG_MAX=\"" + bMax + "\"\n"
                + "GPU_OPP_FIX=\"" + gpuIdx + "\"\n"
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
                + "echo " + lMax + " > /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq; "
                + "echo " + bGov + " > /sys/devices/system/cpu/cpufreq/policy6/scaling_governor; "
                + "echo " + bMax + " > /sys/devices/system/cpu/cpufreq/policy6/scaling_max_freq; "
                + "echo " + gpuIdx + " > /proc/gpufreqv2/fix_target_opp_index; "
                + "echo " + ged + " > /sys/module/ged/parameters/ged_boost_enable; "
                + "echo " + io + " > /sys/block/mmcblk0/queue/scheduler; "
                + "echo " + tcp + " > /proc/sys/net/ipv4/tcp_congestion_control; "
                + "echo " + tb + " > /proc/touch_boost; fi";

        runRootAsync(cmd, "Custom MT6768 settings applied & saved!");
    }

    private void addProfileBtn(LinearLayout row, String label, String prof, String color) {
        Button b = makeButton(label, color);
        b.setOnClickListener(v -> runRootAsync(
                APPLY_BIN + " apply " + prof, "Profile applied: " + label));
        addWeighted(row, b);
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
        card.setBackgroundColor(Color.parseColor("#1A1F29"));
        card.setPadding(28, 24, 28, 24);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, 24);
        card.setLayoutParams(lp);

        TextView tv = new TextView(this);
        tv.setText(heading);
        tv.setTextColor(Color.parseColor("#7AB8FF"));
        tv.setTextSize(15);
        tv.setTypeface(null, Typeface.BOLD);
        tv.setPadding(0, 0, 0, 14);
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
