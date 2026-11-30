package io.github.jsprpg.jarvis;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.IBinder;
import android.util.Log;

import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;
import androidx.core.app.ServiceCompat;
import androidx.core.content.ContextCompat;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Veille de Jarvis, appli fermée : un service de premier plan (petite notification discrète) écoute le canal en
 * direct du serveur (GET /api/live, sujets « timer » et « tasks ») avec l'adresse et le jeton de l'appli, et affiche
 * une vraie notification Android pour les sonneries de minuteur et les annonces (tâche terminée, validation demandée,
 * consigne programmée). Aucun service Google : une simple longue attente HTTP, comme le logiciel PC.
 * Quand l'appli est à l'écran, c'est elle qui sonne et parle : le service ne notifie rien (pas de doublon).
 */
public class JarvisLiveService extends Service {
    private static final String TAG = "JarvisLive";
    static final String PREFS = "jarvis_live";
    static final String CH_SERVICE = "jarvis_service";
    static final String CH_TIMERS = "jarvis_timers";
    static final String CH_ALERTS = "jarvis_alerts";
    static final int ID_SERVICE = 1;
    static final String ACTION_TIMER = "io.github.jsprpg.jarvis.TIMER";

    private volatile boolean running = false;
    private volatile boolean reload = false;
    private volatile HttpURLConnection conn = null;
    private Thread thread = null;

    private static class Unauthorized extends IOException {
        Unauthorized() { super("401"); }
    }

    // ---------------------------------------------------------------- réglages (écrits par l'appli)
    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static boolean configured(Context c) {
        SharedPreferences p = prefs(c);
        return p.getBoolean("enabled", false) && !p.getString("server", "").isEmpty() && !p.getString("token", "").isEmpty();
    }

    /** Active ou coupe la veille ; appelé par l'appli (réglages, appairage, déconnexion). */
    static void configure(Context c, boolean enabled, String server, String token) {
        SharedPreferences.Editor e = prefs(c).edit().putBoolean("enabled", enabled);
        if (server != null) e.putString("server", server.replaceAll("/+$", ""));
        if (token != null) e.putString("token", token);
        e.apply();
        if (configured(c)) start(c, true);
        else c.stopService(new Intent(c, JarvisLiveService.class));
    }

    /** Démarre la veille si elle est activée (ouverture de l'appli, redémarrage du téléphone, mise à jour). */
    static void start(Context c) {
        start(c, false);
    }

    private static void start(Context c, boolean reload) {
        if (!configured(c)) return;
        try {
            ContextCompat.startForegroundService(c, new Intent(c, JarvisLiveService.class).putExtra("reload", reload));
        } catch (Exception e) {      // Android 12+ : démarrage refusé en arrière-plan, l'appli le relancera
            Log.w(TAG, "Démarrage de la veille impossible : " + e);
        }
    }

    // ---------------------------------------------------------------- notifications
    static void channels(Context c) {
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        NotificationChannel svc = new NotificationChannel(CH_SERVICE, "Veille de Jarvis", NotificationManager.IMPORTANCE_MIN);
        svc.setDescription("Notification discrète tant que Jarvis écoute le serveur, appli fermée.");
        svc.setShowBadge(false);
        NotificationChannel timers = new NotificationChannel(CH_TIMERS, "Minuteurs et rappels", NotificationManager.IMPORTANCE_HIGH);
        timers.setDescription("Sonneries des minuteurs, alarmes et rappels de Jarvis.");
        timers.setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM),
                new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build());
        timers.enableVibration(true);
        NotificationChannel alerts = new NotificationChannel(CH_ALERTS, "Tâches et annonces", NotificationManager.IMPORTANCE_HIGH);
        alerts.setDescription("Tâche terminée, validation demandée, consigne programmée.");
        nm.createNotificationChannel(svc);
        nm.createNotificationChannel(timers);
        nm.createNotificationChannel(alerts);
    }

    static PendingIntent openApp(Context c) {
        Intent i = new Intent(c, MainActivity.class).setAction(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
        return PendingIntent.getActivity(c, 0, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    static int notifId(String id) {
        return 100 + (id == null ? 0 : (id.hashCode() & 0x7fffffff) % 1000000);
    }

    private Notification serviceNotification() {
        return new NotificationCompat.Builder(this, CH_SERVICE)
                .setSmallIcon(R.drawable.ic_stat_jarvis)
                .setContentTitle("Jarvis veille")
                .setContentText("Minuteurs et annonces, même appli fermée")
                .setContentIntent(openApp(this))
                .setPriority(NotificationCompat.PRIORITY_MIN)
                .setOngoing(true)
                .setShowWhen(false)
                .setGroup("jarvis.veille")         // groupes distincts : Android ne regroupe pas la sonnerie avec la veille
                .build();
    }

    private PendingIntent timerAction(String id, String what) {
        Intent i = new Intent(this, JarvisLiveService.class).setAction(ACTION_TIMER).putExtra("id", id).putExtra("what", what);
        return PendingIntent.getService(this, notifId(id) * 2 + (what.equals("stop") ? 0 : 1), i,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private void notifyRing(JSONObject ev) {
        String id = ev.optString("id");
        String label = ev.optString("label", "");
        boolean task = ev.optBoolean("task", false);
        String text = ev.optString("say", "");
        if (text.isEmpty()) text = task ? "Jarvis exécute la consigne programmée…" : "C'est l'heure.";
        NotificationCompat.Builder b = new NotificationCompat.Builder(this, CH_TIMERS)
                .setGroup("jarvis." + ev.optString("id"))
                .setSmallIcon(R.drawable.ic_stat_jarvis)
                .setContentTitle(label.isEmpty() ? "Minuteur" : label)
                .setContentText(text)
                .setStyle(new NotificationCompat.BigTextStyle().bigText(text))
                .setCategory(NotificationCompat.CATEGORY_ALARM)
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setContentIntent(openApp(this))
                .setAutoCancel(true)
                .addAction(0, "Arrêter", timerAction(id, "stop"))
                .addAction(0, "+5 min", timerAction(id, "snooze"));
        Notification n = b.build();
        if ("minuteur".equals(ev.optString("kind"))) n.flags |= Notification.FLAG_INSISTENT;   // sonne jusqu'à l'arrêt
        post(notifId(id), n);
    }

    private void notifyResult(JSONObject ev) {
        String label = ev.optString("label", "");
        String text = ev.optString("say", "");
        if (text.isEmpty()) return;
        Notification n = new NotificationCompat.Builder(this, CH_ALERTS)
                .setGroup("jarvis." + ev.optString("id"))
                .setSmallIcon(R.drawable.ic_stat_jarvis)
                .setContentTitle(label.isEmpty() ? "Jarvis" : label)
                .setContentText(text)
                .setStyle(new NotificationCompat.BigTextStyle().bigText(text))
                .setCategory(NotificationCompat.CATEGORY_MESSAGE)
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setContentIntent(openApp(this))
                .setAutoCancel(true)
                .build();
        post(notifId(ev.optString("id")), n);       // remplace la sonnerie de la même consigne
    }

    private void post(int id, Notification n) {
        try {
            NotificationManagerCompat.from(this).notify(id, n);
        } catch (SecurityException e) {             // Android 13+ : notifications refusées par l'utilisateur
            Log.w(TAG, "Notification refusée : " + e);
        }
    }

    private void cancel(String id) {
        NotificationManagerCompat.from(this).cancel(notifId(id));
    }

    // ---------------------------------------------------------------- cycle de vie
    @Override
    public void onCreate() {
        super.onCreate();
        channels(this);
        ServiceCompat.startForeground(this, ID_SERVICE, serviceNotification(),
                Build.VERSION.SDK_INT >= 34 ? ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE : 0);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (!configured(this)) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (intent != null && ACTION_TIMER.equals(intent.getAction())) {
            final String id = intent.getStringExtra("id");
            final String what = intent.getStringExtra("what");
            cancel(id);
            new Thread(() -> timerCommand(id, what), "jarvis-timer").start();
        } else if (running && intent != null && intent.getBooleanExtra("reload", false)) {
            reload = true;                            // nouveaux réglages : on reprend la connexion
            HttpURLConnection c = conn;
            if (c != null) c.disconnect();
        }
        if (!running) {
            running = true;
            thread = new Thread(this::loop, "jarvis-live");
            thread.start();
        }
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        running = false;
        HttpURLConnection c = conn;
        if (c != null) c.disconnect();
        if (thread != null) thread.interrupt();
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    // ---------------------------------------------------------------- écoute du serveur
    private String http(String method, String path, String body, int readTimeout, boolean live) throws IOException {
        SharedPreferences p = prefs(this);
        HttpURLConnection c = (HttpURLConnection) new URL(p.getString("server", "") + path).openConnection();
        if (live) conn = c;          // coupée par onStartCommand / onDestroy
        try {
            c.setRequestMethod(method);
            c.setConnectTimeout(10000);
            c.setReadTimeout(readTimeout);
            c.setRequestProperty("Authorization", "Bearer " + p.getString("token", ""));
            if (body != null) {
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/json");
                try (OutputStream o = c.getOutputStream()) { o.write(body.getBytes(StandardCharsets.UTF_8)); }
            }
            int code = c.getResponseCode();
            if (code == 401) throw new Unauthorized();
            if (code >= 400) throw new IOException("HTTP " + code);
            try (InputStream in = c.getInputStream()) {
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                int n;
                while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
                return out.toString("UTF-8");
            }
        } finally {
            c.disconnect();
            if (live) conn = null;
        }
    }

    private void timerCommand(String id, String what) {
        try {
            http("POST", "/api/timers/" + Uri.encode(id) + "/" + ("snooze".equals(what) ? "snooze" : "stop"),
                    "snooze".equals(what) ? "{\"minutes\":5}" : "{}", 15000, false);
        } catch (Exception e) {
            Log.w(TAG, "Commande du minuteur impossible : " + e);
        }
    }

    private void loop() {
        long seq = -1;
        int fails = 0;
        while (running) {
            try {
                if (reload) { reload = false; seq = -1; }
                if (seq < 0) {      // on part du numéro actuel : rien d'ancien n'est rejoué
                    seq = new JSONObject(http("GET", "/api/live?since=999999999&timeout=0", null, 15000, true)).getLong("seq");
                }
                JSONObject d = new JSONObject(http("GET", "/api/live?since=" + seq + "&topics=timer,tasks&timeout=25", null, 45000, true));
                seq = d.getLong("seq");
                fails = 0;
                JSONArray evs = d.optJSONArray("events");
                for (int k = 0; evs != null && k < evs.length(); k++) handle(evs.getJSONObject(k));
            } catch (Unauthorized e) {         // jeton révoqué : l'appli redemandera l'appairage
                Log.w(TAG, "Jeton refusé par le serveur : veille arrêtée");
                prefs(this).edit().remove("token").apply();
                running = false;
                stopSelf();
                return;
            } catch (Exception e) {
                if (!running) return;
                if (reload) continue;
                fails++;
                try {
                    Thread.sleep(Math.min(60, 5L * fails) * 1000L);
                } catch (InterruptedException ie) {
                    return;
                }
            }
        }
    }

    private void handle(JSONObject ev) {
        String topic = ev.optString("topic"), type = ev.optString("type"), id = ev.optString("id");
        if (topic.equals("tasks")) {
            // validation traitée (panel ou PC) : l'annonce « Validation demandée » n'a plus lieu d'être
            if (type.equals("approval") && !"pending".equals(ev.optString("status"))) cancel("approval-" + id);
            return;
        }
        if (!topic.equals("timer")) return;
        switch (type) {
            case "ring":
                if (!MainActivity.visible) notifyRing(ev);
                break;
            case "result":
                if (!MainActivity.visible) notifyResult(ev);
                break;
            case "stopped":
                cancel(id);
                break;
            default:
                break;
        }
    }
}
