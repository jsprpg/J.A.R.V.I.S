package io.github.jsprpg.jarvis;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.os.Build;
import android.os.IBinder;
import android.os.SystemClock;
import android.util.Log;

import androidx.core.app.NotificationCompat;
import androidx.core.app.ServiceCompat;
import androidx.core.content.ContextCompat;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;

/**
 * « Hey Jarvis » sur le téléphone : écoute en continu le micro et reconnaît le mot d'activation SUR le téléphone
 * (WakeWordDetector : aucun son n'est enregistré ni envoyé). Service de premier plan de type « micro » : Android
 * affiche l'indicateur du micro et une notification avec « Arrêter ». Il ne peut démarrer que pendant que l'appli est
 * à l'écran (règle d'Android) ; il continue ensuite quand on la quitte.
 *
 * Quand le mot est entendu : l'écoute se met en pause (le micro est libéré pour la question), l'appli passe au
 * premier plan et commence à écouter la demande. Elle relance la veille quand l'échange est fini.
 */
public class JarvisWakeService extends Service {
    private static final String TAG = "JarvisWake";
    static final String PREFS = "jarvis_wake";
    private static final String CH = "jarvis_wake";
    private static final String CH_HEARD = "jarvis_wake_heard";
    private static final int ID = 7310, ID_HEARD = 7311;
    private static final String ACTION_STOP = "io.github.jsprpg.jarvis.WAKE_STOP";
    private static final long AUTO_RESUME_MS = 90_000;           // filet de sécurité si l'appli ne relance pas

    static volatile JarvisWakeService running;
    private static volatile boolean paused = false;
    private static volatile long pausedAt = 0;
    private static volatile boolean speaking = false;
    static volatile float lastScore = 0f;

    private Thread worker;
    private volatile boolean stop = false;

    // ---------------------------------------------------------------- réglages
    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static boolean enabled(Context c) {
        return prefs(c).getBoolean("enabled", false);
    }

    static float threshold(Context c) {
        return prefs(c).getFloat("threshold", 0.5f);
    }

    static boolean micAllowed(Context c) {
        return ContextCompat.checkSelfPermission(c, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
    }

    /** Active ou coupe l'écoute (appelé depuis les réglages de l'appli, donc appli à l'écran). */
    static void configure(Context c, boolean on, float threshold) {
        prefs(c).edit().putBoolean("enabled", on).putFloat("threshold", threshold).apply();
        if (on) startIfEnabled(c);
        else c.stopService(new Intent(c, JarvisWakeService.class));
    }

    /** À l'ouverture de l'appli : relance l'écoute si elle est activée (Android l'autorise seulement à ce moment). */
    static void startIfEnabled(Context c) {
        if (!enabled(c) || !micAllowed(c) || running != null) return;
        try {
            ContextCompat.startForegroundService(c, new Intent(c, JarvisWakeService.class));
        } catch (Exception e) {
            Log.w(TAG, "écoute non démarrée : " + e);
        }
    }

    /** L'appli prend le micro (question en cours) : la veille le libère. */
    static void pause() {
        paused = true;
        pausedAt = SystemClock.elapsedRealtime();
    }

    static void resume() {
        paused = false;
    }

    /** Jarvis parle : seuil plus exigeant, pour que sa propre voix ne le déclenche pas. */
    static void setSpeaking(boolean on) {
        speaking = on;
    }

    static boolean isPaused() {
        return paused;
    }

    // ---------------------------------------------------------------- service
    @Override
    public void onCreate() {
        super.onCreate();
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager nm = getSystemService(NotificationManager.class);
        NotificationChannel ch = new NotificationChannel(CH, "« Hey Jarvis »", NotificationManager.IMPORTANCE_MIN);
        ch.setDescription("Indique que Jarvis attend « Hey Jarvis » (reconnu sur le téléphone, rien n'est envoyé).");
        NotificationChannel heard = new NotificationChannel(CH_HEARD, "« Hey Jarvis » entendu", NotificationManager.IMPORTANCE_HIGH);
        heard.setDescription("Quand Jarvis ne peut pas s'ouvrir tout seul : touchez pour lui parler.");
        heard.setSound(null, null);
        nm.createNotificationChannel(ch);
        nm.createNotificationChannel(heard);
    }

    private Notification notification() {
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent stopIt = PendingIntent.getService(this, 1, new Intent(this, JarvisWakeService.class)
                .setAction(ACTION_STOP), PendingIntent.FLAG_IMMUTABLE);
        return new NotificationCompat.Builder(this, CH)
                .setSmallIcon(R.drawable.ic_stat_jarvis)
                .setContentTitle("Jarvis attend « Hey Jarvis »")
                .setContentText("Reconnu sur le téléphone : aucun son n'est envoyé.")
                .setOngoing(true)
                .setSilent(true)
                .setContentIntent(open)
                .addAction(0, "Arrêter", stopIt)
                .build();
    }

    @SuppressLint("MissingPermission")
    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACTION_STOP.equals(intent.getAction())) {
            prefs(this).edit().putBoolean("enabled", false).apply();
            stopSelf();
            return START_NOT_STICKY;
        }
        try {
            ServiceCompat.startForeground(this, ID, notification(),
                    Build.VERSION.SDK_INT >= 30 ? ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE : 0);
        } catch (Exception e) {                        // démarré hors de l'appli : Android refuse le micro
            Log.w(TAG, "micro refusé en arrière-plan : " + e);
            stopSelf();
            return START_NOT_STICKY;
        }
        if (worker == null) {
            running = this;
            paused = false;
            worker = new Thread(this::listen, "jarvis-hey");
            worker.start();
        }
        return START_STICKY;
    }

    static byte[] asset(Context c, String name) throws Exception {
        try (InputStream in = c.getAssets().open("wakeword/" + name); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[65536];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            return out.toByteArray();
        }
    }

    static WakeWordDetector detector(Context c) throws Exception {
        return new WakeWordDetector(asset(c, "melspectrogram.onnx"), asset(c, "embedding_model.onnx"),
                asset(c, "hey_jarvis_v0.1.onnx"));
    }

    @SuppressLint("MissingPermission")
    static AudioRecord openMic() {
        int min = AudioRecord.getMinBufferSize(WakeWordDetector.RATE, AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT);
        AudioRecord rec = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, WakeWordDetector.RATE,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, Math.max(min, WakeWordDetector.CHUNK * 8));
        if (rec.getState() != AudioRecord.STATE_INITIALIZED) {
            rec.release();
            return null;
        }
        rec.startRecording();
        return rec;
    }

    private void listen() {
        WakeWordDetector det;
        try {
            det = detector(this);
        } catch (Exception e) {
            Log.e(TAG, "modèles illisibles", e);
            stopSelf();
            return;
        }
        AudioRecord rec = null;
        short[] chunk = new short[WakeWordDetector.CHUNK];
        long cooldownUntil = 0;
        try {
            while (!stop) {
                if (paused) {
                    if (rec != null) {                // micro libéré pour la question
                        rec.stop();
                        rec.release();
                        rec = null;
                    }
                    if (SystemClock.elapsedRealtime() - pausedAt > AUTO_RESUME_MS) paused = false;
                    SystemClock.sleep(200);
                    continue;
                }
                if (rec == null) {
                    rec = openMic();
                    det.reset();
                    if (rec == null) {                // micro occupé (appel, autre appli) : on réessaie
                        SystemClock.sleep(2000);
                        continue;
                    }
                }
                int got = 0;
                while (got < chunk.length && !stop && !paused) {
                    int n = rec.read(chunk, got, chunk.length - got);
                    if (n <= 0) break;
                    got += n;
                }
                if (got < chunk.length) continue;
                float score = det.process(chunk);
                lastScore = score;
                float thr = threshold(this) + (speaking ? 0.2f : 0f);
                if (score >= Math.min(thr, 0.95f) && SystemClock.elapsedRealtime() > cooldownUntil) {
                    cooldownUntil = SystemClock.elapsedRealtime() + 2000;
                    det.reset();
                    pause();                         // la question prend le micro
                    heard(score);
                }
            }
        } catch (Exception e) {
            Log.e(TAG, "écoute interrompue", e);
        } finally {
            if (rec != null) {
                try {
                    rec.stop();
                } catch (Exception ignored) {
                }
                rec.release();
            }
            det.close();
        }
    }

    /** Mot entendu : l'appli écoute la demande ; ouverte au premier plan si elle ne l'est pas. */
    private void heard(float score) {
        Log.i(TAG, "« Hey Jarvis » entendu (" + score + ")");
        if (MainActivity.visible && JarvisAssistPlugin.emitWake(score)) return;
        Intent open = new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT)
                .putExtra("jarvis_wake", score);
        try {
            startActivity(open);   // permis quand le contrôle des applis (accessibilité) est actif
        } catch (Exception e) {
            Log.w(TAG, "ouverture impossible : " + e);
        }
        // si Android a refusé l'ouverture : notification à toucher (pleine page si l'écran est verrouillé)
        new android.os.Handler(getMainLooper()).postDelayed(() -> {
            if (MainActivity.visible) return;
            PendingIntent pi = PendingIntent.getActivity(this, 2, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
            Notification n = new NotificationCompat.Builder(this, CH_HEARD)
                    .setSmallIcon(R.drawable.ic_stat_jarvis)
                    .setContentTitle("Je vous écoute")
                    .setContentText("Touchez pour parler à Jarvis.")
                    .setPriority(NotificationCompat.PRIORITY_HIGH)
                    .setCategory(NotificationCompat.CATEGORY_CALL)
                    .setAutoCancel(true)
                    .setTimeoutAfter(20_000)
                    .setContentIntent(pi)
                    .setFullScreenIntent(pi, true)
                    .build();
            getSystemService(NotificationManager.class).notify(ID_HEARD, n);
            resume();                                 // personne ne prend la question : la veille reprend
        }, 1500);
    }

    static void clearHeard(Context c) {
        c.getSystemService(NotificationManager.class).cancel(ID_HEARD);
    }

    @Override
    public void onDestroy() {
        stop = true;
        running = null;
        if (worker != null) worker.interrupt();
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
