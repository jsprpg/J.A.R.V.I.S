package io.github.jsprpg.jarvis;

import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.media.AudioManager;
import android.net.Uri;
import android.os.SystemClock;
import android.view.KeyEvent;

import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

/**
 * Jarvis agit avec les autres applications du téléphone :
 * ouvrir un lien d'application (Maps, YouTube Music, tel:, sms:, wa.me…), ouvrir une appli installée par son nom,
 * lister les applis, piloter la lecture en cours (pause, suivant, volume).
 * Un appel ou un message n'est jamais envoyé : le numéroteur ou l'appli de message s'ouvre, pré-rempli.
 */
@CapacitorPlugin(name = "JarvisApps")
public class JarvisAppsPlugin extends Plugin {

    static String norm(String s) {
        if (s == null) return "";
        String n = Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}", "");
        return n.toLowerCase(Locale.ROOT).replace('-', ' ').replace('_', ' ').trim().replaceAll("\\s+", " ");
    }

    private boolean tryOpen(String url) {
        if (url == null || url.isEmpty()) return false;
        String scheme = Uri.parse(url).getScheme();
        if (scheme == null || scheme.equalsIgnoreCase("file") || scheme.equalsIgnoreCase("content")
                || scheme.equalsIgnoreCase("javascript")) return false;
        try {
            Intent i = url.startsWith("intent:") ? Intent.parseUri(url, Intent.URI_INTENT_SCHEME)
                    : new Intent(Intent.ACTION_VIEW, Uri.parse(url));
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            getActivity().startActivity(i);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    @PluginMethod
    public void openUrl(PluginCall call) {
        String url = call.getString("url");
        String fallback = call.getString("fallback");
        if (tryOpen(url) || tryOpen(fallback)) {
            call.resolve();
        } else {
            call.reject("Aucune application ne sait ouvrir ce lien.");
        }
    }

    private static class App {
        String name, pkg;
        App(String n, String p) { name = n; pkg = p; }
    }

    private List<App> launcherApps() {
        PackageManager pm = getContext().getPackageManager();
        Intent main = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        List<App> out = new ArrayList<>();
        for (ResolveInfo ri : pm.queryIntentActivities(main, 0)) {
            String pkg = ri.activityInfo.packageName;
            if (pkg.equals(getContext().getPackageName())) continue;
            out.add(new App(ri.loadLabel(pm).toString(), pkg));
        }
        out.sort(Comparator.comparing(a -> a.name.toLowerCase(Locale.ROOT)));
        return out;
    }

    /** Noms français ↔ noms anglais des applis courantes (téléphone réglé dans l'une ou l'autre langue). */
    private static final String[][] ALIASES = {
            {"horloge", "clock", "reveil", "alarme", "minuteur"}, {"parametres", "settings", "reglages"},
            {"appareil photo", "camera"}, {"photos", "galerie", "gallery"}, {"messages", "sms", "textos"},
            {"telephone", "phone", "appels"}, {"contacts", "repertoire"}, {"agenda", "calendar", "calendrier"},
            {"calculatrice", "calculator"}, {"fichiers", "files", "gestionnaire de fichiers"},
            {"navigateur", "chrome", "browser"}, {"meteo", "weather"}, {"musique", "music"},
            {"enregistreur", "recorder", "dictaphone"}, {"youtube music", "yt music", "ytmusic"},
            {"maps", "google maps", "plans", "carte"}, {"play store", "google play", "store"},
    };

    private static List<String> variants(String want) {
        List<String> out = new ArrayList<>();
        out.add(want);
        for (String[] group : ALIASES) {
            for (String g : group) {
                if (g.equals(want)) {
                    for (String x : group) if (!out.contains(x)) out.add(x);
                    break;
                }
            }
        }
        return out;
    }

    private App find(String name) {
        List<App> apps = launcherApps();
        App best = null;
        int bestScore = 0;
        for (String want : variants(norm(name))) {
            for (App a : apps) {
                String n = norm(a.name);
                int score = n.equals(want) ? 100 : n.startsWith(want) ? 80 - n.length() / 10
                        : n.contains(want) ? 60 - n.length() / 10
                        : a.pkg.toLowerCase(Locale.ROOT).contains(want.replace(" ", "")) ? 40 : 0;
                if (score > bestScore) { bestScore = score; best = a; }
            }
        }
        return best;
    }

    @PluginMethod
    public void listApps(PluginCall call) {
        String q = norm(call.getString("query", ""));
        JSArray arr = new JSArray();
        for (App a : launcherApps()) {
            if (q.isEmpty() || norm(a.name).contains(q)) {
                JSObject o = new JSObject();
                o.put("name", a.name);
                o.put("package", a.pkg);
                arr.put(o);
            }
        }
        JSObject res = new JSObject();
        res.put("apps", arr);
        call.resolve(res);
    }

    @PluginMethod
    public void launchApp(PluginCall call) {
        App app = find(call.getString("name", ""));
        if (app == null) {
            call.reject("Application introuvable sur ce téléphone.");
            return;
        }
        Intent i = getContext().getPackageManager().getLaunchIntentForPackage(app.pkg);
        if (i == null) {
            call.reject("Cette application ne peut pas être ouverte directement.");
            return;
        }
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        getActivity().startActivity(i);
        JSObject res = new JSObject();
        res.put("name", app.name);
        res.put("package", app.pkg);
        call.resolve(res);
    }

    @PluginMethod
    public void mediaKey(PluginCall call) {
        String action = call.getString("action", "");
        int times = Math.max(1, Math.min(call.getInt("times", 1), 25));
        AudioManager am = (AudioManager) getContext().getSystemService(Context.AUDIO_SERVICE);
        if (am == null) {
            call.reject("Audio indisponible.");
            return;
        }
        switch (action) {
            case "volume_plus":
            case "volume_moins":
                for (int k = 0; k < times; k++) {
                    am.adjustStreamVolume(AudioManager.STREAM_MUSIC, action.equals("volume_plus")
                            ? AudioManager.ADJUST_RAISE : AudioManager.ADJUST_LOWER, AudioManager.FLAG_SHOW_UI);
                }
                break;
            case "muet":
                am.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_TOGGLE_MUTE, AudioManager.FLAG_SHOW_UI);
                break;
            default:
                int code;
                switch (action) {
                    case "suivant": code = KeyEvent.KEYCODE_MEDIA_NEXT; break;
                    case "precedent": code = KeyEvent.KEYCODE_MEDIA_PREVIOUS; break;
                    case "stop": code = KeyEvent.KEYCODE_MEDIA_STOP; break;
                    case "lecture_pause": code = KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE; break;
                    default:
                        call.reject("Action inconnue : " + action);
                        return;
                }
                long t = SystemClock.uptimeMillis();
                am.dispatchMediaKeyEvent(new KeyEvent(t, t, KeyEvent.ACTION_DOWN, code, 0));
                am.dispatchMediaKeyEvent(new KeyEvent(t, t, KeyEvent.ACTION_UP, code, 0));
        }
        JSObject res = new JSObject();
        res.put("volume", am.getStreamVolume(AudioManager.STREAM_MUSIC));
        res.put("max", am.getStreamMaxVolume(AudioManager.STREAM_MUSIC));
        call.resolve(res);
    }
}
