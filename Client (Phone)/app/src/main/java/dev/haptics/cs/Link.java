package dev.haptics.cs;

import android.app.*;
import android.content.*;
import android.media.AudioAttributes;
import android.os.*;
import org.java_websocket.client.WebSocketClient;
import org.java_websocket.handshake.ServerHandshake;
import org.json.*;
import java.net.URI;
import java.util.Collections;

public class Link extends Service {
    static String status = "Disconnected";
    static boolean running;
    private final Handler main = new Handler(Looper.getMainLooper());
    private WebSocketClient socket;
    private String host;
    private int port, retry;
    private PowerManager.WakeLock wake;
    private final Handler power = new Handler(Looper.getMainLooper());
    private final Runnable renew = new Runnable() {
        @Override public void run() {
            wake.acquire(15 * 60_000L);
            power.postDelayed(this, 10 * 60_000L);
        }
    };
    private NotificationManager notifications;
    private android.graphics.Bitmap badge;

    static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences("settings", MODE_PRIVATE);
    }

    static void pulse(Context context, String kind, int ms, int power, int count) {
        SharedPreferences p = prefs(context);
        if (!kind.equals("test") && !p.getBoolean(kind, true)) return;
        Vibrator motor = context.getSystemService(Vibrator.class);
        if (!motor.hasVibrator()) return;

        int level = motor.hasAmplitudeControl()
            ? Math.max(179, power) : VibrationEffect.DEFAULT_AMPLITUDE;
        int n = Math.min(count, 5);
        long[] times = new long[n * 2];
        int[] amplitudes = new int[n * 2];
        for (int i = 0; i < n; i++) {
            times[2*i] = i == 0 ? 0 : kind.equals("fire") ? 14 : 55;
            times[2*i+1] = ms;
            amplitudes[2*i+1] = level;
        }
        motor.vibrate(VibrationEffect.createWaveform(times, amplitudes, -1),
            new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).build());
    }

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public void onCreate() {
        notifications = getSystemService(NotificationManager.class);
        android.graphics.BitmapFactory.Options options = new android.graphics.BitmapFactory.Options();
        options.inSampleSize = 8;
        badge = android.graphics.BitmapFactory.decodeResource(getResources(), R.drawable.haptics, options);
        notifications.createNotificationChannel(new NotificationChannel(
            "link", "Phone connection", NotificationManager.IMPORTANCE_LOW));
        wake = getSystemService(PowerManager.class).newWakeLock(
            PowerManager.PARTIAL_WAKE_LOCK, "HaptiCS:connection");
        wake.setReferenceCounted(false);
    }

    private Notification notification() {
        PendingIntent open = PendingIntent.getActivity(this, 0,
            new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent stop = PendingIntent.getService(this, 1,
            new Intent(this, Link.class).setAction("stop"), PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this, "link").setSmallIcon(R.drawable.notification_wave)
            .setLargeIcon(badge)
            .setContentTitle(getString(R.string.app_name)).setContentText(status).setOngoing(true)
            .setOnlyAlertOnce(true).setContentIntent(open)
            .addAction(new Notification.Action.Builder(null, "Disconnect", stop).build()).build();
    }

    private void update(String text) {
        status = text;
        notifications.notify(1, notification());
    }

    @Override public int onStartCommand(Intent i, int flags, int id) {
        if (i == null || "stop".equals(i.getAction())) {
            stopSelf();
            return START_NOT_STICKY;
        }
        reset();
        host = i.getStringExtra("ip");
        port = i.getIntExtra("port", 8765);
        running = true;
        status = "Connecting to " + host + ":" + port;
        startForeground(1, notification());
        power.removeCallbacks(renew);
        renew.run();
        retry = 1;
        connect();
        return START_NOT_STICKY;
    }

    private void connect() {
        socket = new WebSocketClient(URI.create("ws://" + host + ":" + port + "/haptics"),
                new org.java_websocket.drafts.Draft_6455(), Collections.emptyMap(), 4000) {
            @Override public void onOpen(ServerHandshake h) {
                main.post(() -> {
                    if (socket != this) return;
                    prefs(Link.this).edit().putString("ip", host).putInt("port", port).apply();
                    retry = 1;
                    update("Connected  •  " + host + ":" + port);
                });
            }
            @Override public void onMessage(String message) {
                main.post(() -> {
                    if (socket != this) return;
                    try {
                        JSONObject j = new JSONObject(message);
                        String kind = j.getString("kind");
                        int ms = j.getInt("ms"), power = j.getInt("power"), n = j.getInt("count");
                        if (kind.matches("fire|damage|jump|test") && ms > 0 && ms <= 120 &&
                            power > 0 && power <= 255 && n > 0)
                            pulse(Link.this, kind, ms, power, n);
                    } catch (JSONException ignored) {}
                });
            }
            private void lost() {
                main.post(() -> {
                    if (socket != this) return;
                    reset();
                    update("Offline  •  Retrying in " + retry + "s");
                    main.postDelayed(Link.this::connect, retry * 1000L);
                    retry = Math.min(10, retry * 2);
                });
            }
            @Override public void onClose(int code, String reason, boolean remote) { lost(); }
            @Override public void onError(Exception e) { lost(); }
        };
        socket.setConnectionLostTimeout(12);
        socket.setTcpNoDelay(true);
        socket.connect();
        WebSocketClient attempt = socket;
        main.postDelayed(() -> {
            if (socket == attempt && !attempt.isOpen()) {
                attempt.onError(new java.io.IOException("Handshake timed out"));
            }
        }, 7000);
    }

    private void reset() {
        main.removeCallbacksAndMessages(null);
        WebSocketClient old = socket;
        socket = null;
        if (old != null) new Thread(() -> {
            try {
                if (old.getSocket() != null) old.getSocket().close();
            } catch (java.io.IOException ignored) {}
            old.close();
        }).start();
    }

    @Override public void onDestroy() {
        reset();
        power.removeCallbacks(renew);
        if (wake.isHeld()) wake.release();
        running = false;
        status = "Disconnected";
        stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }
}
