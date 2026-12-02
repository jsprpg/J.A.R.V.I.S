package io.github.jsprpg.jarvis;

import android.Manifest;
import android.content.ComponentName;
import android.content.Intent;
import android.media.AudioRecord;
import android.os.SystemClock;
import android.provider.Settings;
import android.view.accessibility.AccessibilityNodeInfo;

import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;

import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

/**
 * Assistant mains libres :
 * - « Hey Jarvis » (JarvisWakeService) : activer, sensibilité, pause pendant une question, test de détection ;
 * - pilotage des applis (JarvisControlService, service d'accessibilité) : lire l'écran, appuyer, écrire, défiler.
 */
@CapacitorPlugin(name = "JarvisAssist",
        permissions = { @Permission(alias = "microphone", strings = { Manifest.permission.RECORD_AUDIO }) })
public class JarvisAssistPlugin extends Plugin {
    private static volatile JarvisAssistPlugin current;

    @Override
    public void load() {
        current = this;
        wakeFromIntent(getActivity().getIntent());
    }

    @Override
    protected void handleOnNewIntent(Intent intent) {
        super.handleOnNewIntent(intent);
        wakeFromIntent(intent);
    }

    private void wakeFromIntent(Intent intent) {
        if (intent == null || !intent.hasExtra("jarvis_wake")) return;
        float score = intent.getFloatExtra("jarvis_wake", 0f);
        intent.removeExtra("jarvis_wake");
        JarvisWakeService.clearHeard(getContext());
        JSObject ev = new JSObject();
        ev.put("score", score);
        notifyListeners("wake", ev, true);
    }

    /** Appelé par le service quand « Hey Jarvis » est entendu et que l'appli est à l'écran. */
    static boolean emitWake(float score) {
        JarvisAssistPlugin p = current;
        if (p == null || p.getBridge() == null) return false;
        JSObject ev = new JSObject();
        ev.put("score", score);
        p.notifyListeners("wake", ev, true);
        return true;
    }

    // ---------------------------------------------------------------- « Hey Jarvis »
    private JSObject wakeState() {
        JSObject res = new JSObject();
        res.put("enabled", JarvisWakeService.enabled(getContext()));
        res.put("running", JarvisWakeService.running != null);
        res.put("threshold", JarvisWakeService.threshold(getContext()));
        res.put("mic", JarvisWakeService.micAllowed(getContext()));
        res.put("control", JarvisControlService.instance != null);
        return res;
    }

    @PluginMethod
    public void wakeSet(PluginCall call) {
        if (call.getBoolean("enabled", false) && getPermissionState("microphone") != PermissionState.GRANTED) {
            requestPermissionForAlias("microphone", call, "wakeAfterPermission");
            return;
        }
        applyWake(call);
    }

    @PermissionCallback
    private void wakeAfterPermission(PluginCall call) {
        applyWake(call);
    }

    private void applyWake(PluginCall call) {
        boolean on = call.getBoolean("enabled", false) && JarvisWakeService.micAllowed(getContext());
        double thr = call.getDouble("threshold", (double) JarvisWakeService.threshold(getContext()));
        JarvisWakeService.configure(getContext(), on, (float) Math.max(0.2, Math.min(0.9, thr)));
        call.resolve(wakeState());
    }

    @PluginMethod
    public void wakeStatus(PluginCall call) {
        call.resolve(wakeState());
    }

    @PluginMethod
    public void wakePause(PluginCall call) {
        JarvisWakeService.pause();
        SystemClock.sleep(250);                       // le temps que le micro soit libéré
        call.resolve();
    }

    @PluginMethod
    public void wakeResume(PluginCall call) {
        JarvisWakeService.resume();
        JarvisWakeService.startIfEnabled(getContext());
        call.resolve();
    }

    @PluginMethod
    public void wakeSpeaking(PluginCall call) {
        JarvisWakeService.setSpeaking(call.getBoolean("on", false));
        call.resolve();
    }

    /** Test de détection : écoute quelques secondes et donne le meilleur score (pour régler la sensibilité).
     *  Analyse aussi les enregistrements .wav (16 kHz mono) déposés dans Android/data/…/files/wake-test. */
    @PluginMethod
    public void wakeTest(PluginCall call) {
        int seconds = Math.max(2, Math.min(call.getInt("seconds", 4), 8));
        boolean wasPaused = JarvisWakeService.isPaused();
        JarvisWakeService.pause();
        JSObject res = new JSObject();
        try (WakeWordDetector det = JarvisWakeService.detector(getContext())) {
            JSArray files = new JSArray();
            File dir = getContext().getExternalFilesDir("wake-test");
            File[] wavs = dir == null ? null : dir.listFiles((d, n) -> n.toLowerCase().endsWith(".wav"));
            if (wavs != null) {
                Arrays.sort(wavs);
                for (File f : wavs) {
                    det.reset();
                    JSObject o = new JSObject();
                    o.put("name", f.getName());
                    o.put("max", maxScore(det, readWav(f)));
                    files.put(o);
                }
            }
            res.put("files", files);
            if (JarvisWakeService.micAllowed(getContext()) && call.getBoolean("mic", true)) {
                SystemClock.sleep(250);
                AudioRecord rec = JarvisWakeService.openMic();
                float best = 0f;
                if (rec != null) {
                    det.reset();
                    short[] chunk = new short[WakeWordDetector.CHUNK];
                    int chunks = seconds * WakeWordDetector.RATE / WakeWordDetector.CHUNK;
                    for (int i = 0; i < chunks; i++) {
                        int got = 0;
                        while (got < chunk.length) {
                            int n = rec.read(chunk, got, chunk.length - got);
                            if (n <= 0) break;
                            got += n;
                        }
                        if (got == chunk.length) best = Math.max(best, det.process(chunk));
                    }
                    rec.stop();
                    rec.release();
                    res.put("mic", best);
                } else {
                    res.put("micError", "Micro occupé.");
                }
            }
            res.put("threshold", JarvisWakeService.threshold(getContext()));
            call.resolve(res);
        } catch (Exception e) {
            call.reject("Test impossible : " + e.getMessage());
        } finally {
            if (!wasPaused) JarvisWakeService.resume();
        }
    }

    private static short[] readWav(File f) throws Exception {
        byte[] all;
        try (InputStream in = new FileInputStream(f)) {
            all = new byte[(int) f.length()];
            int off = 0, n;
            while (off < all.length && (n = in.read(all, off, all.length - off)) > 0) off += n;
        }
        int pos = 12;                                 // en-tête RIFF/WAVE, puis on cherche le bloc « data »
        while (pos + 8 <= all.length) {
            String id = new String(all, pos, 4, "US-ASCII");
            int size = ByteBuffer.wrap(all, pos + 4, 4).order(ByteOrder.LITTLE_ENDIAN).getInt();
            if (id.equals("data")) {
                int len = Math.min(size, all.length - pos - 8) / 2;
                short[] s = new short[len];
                ByteBuffer.wrap(all, pos + 8, len * 2).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer().get(s);
                return s;
            }
            pos += 8 + size;
        }
        throw new IllegalArgumentException("fichier WAV sans données : " + f.getName());
    }

    private static float maxScore(WakeWordDetector det, short[] pcm) throws Exception {
        float best = 0f;
        short[] chunk = new short[WakeWordDetector.CHUNK];
        for (int i = 0; i + WakeWordDetector.CHUNK <= pcm.length; i += WakeWordDetector.CHUNK) {
            System.arraycopy(pcm, i, chunk, 0, WakeWordDetector.CHUNK);
            best = Math.max(best, det.process(chunk));
        }
        return best;
    }

    // ---------------------------------------------------------------- pilotage des applis
    private JarvisControlService control(PluginCall call) {
        JarvisControlService s = JarvisControlService.instance;
        if (s == null) {
            call.resolve(text("Le contrôle des applis n'est pas activé : l'utilisateur doit l'autoriser dans l'appli "
                    + "Jarvis (Réglages ⋮ → Contrôle des applis → Autoriser), puis activer Jarvis dans l'écran "
                    + "Accessibilité d'Android."));
            return null;
        }
        String no = s.refusal();
        if (no != null) {
            call.resolve(text(no));
            return null;
        }
        return s;
    }

    private static JSObject text(String t) {
        JSObject o = new JSObject();
        o.put("text", t);
        return o;
    }

    /** Après avoir piloté une autre appli : Jarvis revient au premier plan (l'utilisateur retrouve la conversation). */
    @PluginMethod
    public void bringToFront(PluginCall call) {
        try {
            getContext().startActivity(new Intent(getContext(), MainActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP));
        } catch (Exception ignored) {
        }
        call.resolve();
    }

    @PluginMethod
    public void controlStatus(PluginCall call) {
        JSObject res = new JSObject();
        res.put("enabled", JarvisControlService.instance != null);
        call.resolve(res);
    }

    @PluginMethod
    public void openControlSettings(PluginCall call) {
        Intent i = new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        // Android 13+ : ouvre directement la fiche de Jarvis quand c'est possible
        ComponentName cn = new ComponentName(getContext(), JarvisControlService.class);
        i.putExtra(":settings:fragment_args_key", cn.flattenToString());
        getActivity().startActivity(i);
        call.resolve();
    }

    @PluginMethod
    public void screen(PluginCall call) {
        JarvisControlService s = JarvisControlService.instance;
        if (s == null) {
            control(call);
            return;
        }
        SystemClock.sleep(Math.max(0, Math.min(call.getInt("attendre", 600), 3000)));   // l'écran finit de s'afficher
        JSObject res = text(s.read());
        if (call.getBoolean("image", false) && s.refusal() == null) {
            s.capture(b64 -> {
                if (b64 != null) {
                    JSArray imgs = new JSArray();
                    imgs.put(b64);
                    res.put("images", imgs);
                }
                call.resolve(res);
            });
        } else {
            call.resolve(res);
        }
    }

    @PluginMethod
    public void tap(PluginCall call) {
        JarvisControlService s = control(call);
        if (s == null) return;
        AccessibilityNodeInfo n = s.find(call.getInt("numero"), call.getString("texte"));
        if (n == null) {
            call.resolve(text("Élément introuvable : relis l'écran (device_screen) et donne son numéro."));
            return;
        }
        s.tap(n, msg -> call.resolve(text(msg)));
    }

    @PluginMethod
    public void type(PluginCall call) {
        JarvisControlService s = control(call);
        if (s == null) return;
        AccessibilityNodeInfo n = s.find(call.getInt("numero"), call.getString("champ"));
        if (n == null) {
            call.resolve(text("Champ introuvable : relis l'écran (device_screen) et donne son numéro."));
            return;
        }
        call.resolve(text(s.type(n, call.getString("valeur", ""))));
    }

    @PluginMethod
    public void scroll(PluginCall call) {
        JarvisControlService s = control(call);
        if (s == null) return;
        call.resolve(text(s.scroll(call.getString("direction", "bas"))));
    }

    @PluginMethod
    public void nav(PluginCall call) {
        JarvisControlService s = control(call);
        if (s == null) return;
        call.resolve(text(s.nav(call.getString("ou", ""))));
    }
}
