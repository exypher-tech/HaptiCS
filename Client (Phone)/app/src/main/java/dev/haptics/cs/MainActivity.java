package dev.haptics.cs;

import android.app.Activity;
import android.content.*;

import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.text.InputType;
import android.util.Patterns;
import android.view.*;
import android.widget.*;

public class MainActivity extends Activity {
    private static final int BG = 0xff10151d, PANEL = 0xff202c3a, MINT = 0xff64e4bf, WHITE = 0xffeef5fb;
    private LinearLayout body;
    private TextView state;
    private Button connect, disconnect;
    private LinearLayout nearby;
    private TextView heading;
    private EditText ip, port;
    private Button manual;
    private boolean showManual;
    private Discovery discovery;
    private final java.util.Map<String, Long> seen = new java.util.HashMap<>();
    private SharedPreferences prefs;
    private int dp(int x) { return Math.round(x * getResources().getDisplayMetrics().density); }

    private <T extends View> T add(T view, int color) {
        LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(-1, -2);
        layout.topMargin = dp(10);
        GradientDrawable box = new GradientDrawable();
        box.setColor(color);
        box.setCornerRadius(dp(13));
        view.setBackground(box);
        view.setPadding(dp(16), dp(13), dp(16), dp(13));
        body.addView(view, layout);
        return view;
    }

    private TextView text(String s, int size, int color) {
        TextView t = add(new TextView(this), BG);
        t.setText(s);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setPadding(0, dp(5), 0, dp(3));
        return t;
    }

    private EditText field(String hint, String initial, int type) {
        EditText e = add(new EditText(this), PANEL);
        e.setInputType(type);
        e.setSingleLine();
        e.setHint(hint);
        e.setContentDescription(hint);
        e.setText(initial);
        e.setTextColor(WHITE);
        return e;
    }

    private Button button(String title, boolean primary, View.OnClickListener action) {
        Button b = add(new Button(this), primary ? MINT : PANEL);
        b.setText(title);
        b.setAllCaps(false);
        b.setTextColor(primary ? BG : WHITE);
        b.setOnClickListener(action);
        return b;
    }

    private void toggle(String title, String key) {
        Switch s = add(new Switch(this), PANEL);
        s.setText(title);
        s.setTextSize(16);
        s.setChecked(prefs.getBoolean(key, true));
        s.setOnCheckedChangeListener((v, on) -> prefs.edit().putBoolean(key, on).apply());
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs = Link.prefs(this);
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(BG);
        scroll.setOnApplyWindowInsetsListener((v, i) -> {
            v.setPadding(i.getSystemWindowInsetLeft(), i.getSystemWindowInsetTop(),
                         i.getSystemWindowInsetRight(), i.getSystemWindowInsetBottom());
            return i;
        });
        body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(22), dp(16), dp(22), dp(36));
        scroll.addView(body);
        setContentView(scroll);
        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(0, dp(8), 0, dp(4));
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.haptics);
        logo.setScaleType(ImageView.ScaleType.FIT_CENTER);
        header.addView(logo, dp(62), dp(62));
        TextView title = new TextView(this);
        title.setText(R.string.app_name);
        title.setTextSize(30);
        title.setTextColor(WHITE);
        title.setPadding(dp(12), 0, 0, 0);
        header.addView(title);
        body.addView(header, -1, -2);
        state = text(Link.status, 16, MINT);
        heading = text("Looking for PCs…", 16, WHITE);
        nearby = new LinearLayout(this);
        nearby.setOrientation(LinearLayout.VERTICAL);
        body.addView(nearby, -1, -2);
        manual = button("Enter address manually", false, v -> {
            showManual = !showManual;
            updatePicker();
        });
        ip = field("PC IPv4 address", prefs.getString("ip", ""), InputType.TYPE_CLASS_PHONE);
        port = field("Port", "" + prefs.getInt("port", 8765), InputType.TYPE_CLASS_NUMBER);
        connect = button("Connect", true, v -> {
            String host = ip.getText().toString().trim();
            if (!Patterns.IP_ADDRESS.matcher(host).matches() || host.contains(":")) {
                ip.setError("Enter the PC IPv4 address");
                return;
            }
            int number;
            try { number = Integer.parseInt(port.getText().toString()); }
            catch (NumberFormatException e) { number = 0; }
            if (number < 1 || number > 65535) {
                port.setError("Use 1–65535");
                return;
            }
            startLink(host, number);
        });
        disconnect = button("Disconnect", false, v -> stopService(new Intent(this, Link.class)));
        toggle("Firing feedback", "fire");
        toggle("Damage feedback", "damage");
        Vibrator motor = getSystemService(Vibrator.class);
        toggle("Jump feedback", "jump");
        text(!motor.hasVibrator() ? "No vibration motor" : motor.hasAmplitudeControl()
            ? "Adjust individual effects on your PC." : "Fixed intensity on this device", 15, WHITE);
        button("Test Vibration", false, v -> Link.pulse(this, "test", 100, 255, 2));
    }

    private void startLink(String host, int number) {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS")
                != android.content.pm.PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 1);
        startForegroundService(new Intent(this, Link.class).putExtra("ip", host).putExtra("port", number));
    }

    private void found(String name, String host, int number) {
        if (discovery == null || Link.running) return;
        String key = host + ":" + number;
        if (seen.size() >= 32 && !seen.containsKey(key)) return;
        if (seen.put(key, SystemClock.elapsedRealtime()) != null) return;
        Button pc = new Button(this);
        pc.setTag(key);
        pc.setAllCaps(false);
        pc.setText(name + "   •   " + key);
        pc.setBackgroundTintList(android.content.res.ColorStateList.valueOf(MINT));
        pc.setTextColor(BG);
        pc.setOnClickListener(v -> {
            ip.setText(host);
            port.setText(String.valueOf(number));
            startLink(host, number);
        });
        nearby.addView(pc, -1, -2);
        heading.setText("Tap a PC to connect");
    }

    private void stopSearch() {
        if (discovery == null) return;
        discovery.stopSearch();
        discovery = null;
        seen.clear();
        nearby.removeAllViews();
    }

    private void updatePicker() {
        if (Link.running) stopSearch();
        else if (discovery == null) {
            discovery = new Discovery((name, host, number) -> {
                Thread sender = Thread.currentThread();
                runOnUiThread(() -> {
                    if (sender == discovery) found(name, host, number);
                });
            });
            discovery.start();
        }
        for (int i = nearby.getChildCount() - 1; i >= 0; i--) {
            String key = (String) nearby.getChildAt(i).getTag();
            if (SystemClock.elapsedRealtime() - seen.get(key) > 8000) {
                seen.remove(key);
                nearby.removeViewAt(i);
            }
        }
        if (seen.isEmpty()) heading.setText("Looking for PCs… Start the server on your PC.");
        int picker = Link.running ? View.GONE : View.VISIBLE;
        heading.setVisibility(picker);
        nearby.setVisibility(picker);
        manual.setVisibility(picker);
        manual.setText(showManual ? "Hide manual settings" : "Enter address manually");
        int fields = showManual ? picker : View.GONE;
        ip.setVisibility(fields);
        port.setVisibility(fields);
        connect.setVisibility(fields);
    }

    private final Runnable refresh = new Runnable() {
        public void run() {
            state.setText(Link.status);
            updatePicker();
            disconnect.setVisibility(Link.running ? View.VISIBLE : View.GONE);
            state.postDelayed(this, 400);
        }
    };
    @Override protected void onResume() { super.onResume(); refresh.run(); }
    @Override protected void onPause() { state.removeCallbacks(refresh); stopSearch(); super.onPause(); }
}
