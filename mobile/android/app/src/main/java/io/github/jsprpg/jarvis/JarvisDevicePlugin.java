package io.github.jsprpg.jarvis;

import android.Manifest;
import android.app.NotificationManager;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.net.Uri;
import android.os.Build;
import android.os.PowerManager;
import android.provider.AlarmClock;
import android.provider.CalendarContract;
import android.provider.Settings;

import androidx.core.content.ContextCompat;

import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

/**
 * 1) Configuration en une fois : toutes les autorisations ordinaires demandées ensemble, puis les accès spéciaux
 *    qu'Android impose d'activer à la main (contrôle des applis, lecture des notifications, Ne pas déranger,
 *    réglages système, batterie), ouverts l'un après l'autre.
 * 2) Actions en arrière-plan, sans ouvrir aucune appli à l'écran : alarme et minuteur du téléphone, lampe torche,
 *    Ne pas déranger, luminosité, événement dans l'agenda du téléphone.
 */
@CapacitorPlugin(name = "JarvisDevice",
        permissions = {
                @Permission(alias = "micro", strings = { Manifest.permission.RECORD_AUDIO }),
                @Permission(alias = "notifications", strings = { Manifest.permission.POST_NOTIFICATIONS }),
                @Permission(alias = "sms", strings = { Manifest.permission.SEND_SMS }),
                @Permission(alias = "contacts", strings = { Manifest.permission.READ_CONTACTS }),
                @Permission(alias = "agenda", strings = { Manifest.permission.READ_CALENDAR, Manifest.permission.WRITE_CALENDAR }),
        })
public class JarvisDevicePlugin extends Plugin {

    // ---------------------------------------------------------------- configuration en une fois
    private boolean has(String perm) {
        return ContextCompat.checkSelfPermission(getContext(), perm) == PackageManager.PERMISSION_GRANTED;
    }

    private static final String[] SPECIAL = { "controle", "lecture_notifications", "ne_pas_deranger", "reglages_systeme", "batterie" };

    private boolean special(String item) {
        Context c = getContext();
        switch (item) {
            case "controle":
                String on = Settings.Secure.getString(c.getContentResolver(), Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
                return JarvisControlService.instance != null || (on != null && on.contains(c.getPackageName() + "/"));
            case "lecture_notifications":
                return JarvisNotificationListener.granted(c);
            case "ne_pas_deranger":
                return c.getSystemService(NotificationManager.class).isNotificationPolicyAccessGranted();
            case "reglages_systeme":
                return Settings.System.canWrite(c);
            case "batterie":
                return c.getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(c.getPackageName());
            default:
                return false;
        }
    }

    private JSObject status() {
        JSObject o = new JSObject();
        JSObject runtime = new JSObject();
        runtime.put("micro", has(Manifest.permission.RECORD_AUDIO));
        runtime.put("notifications", Build.VERSION.SDK_INT < 33 || has(Manifest.permission.POST_NOTIFICATIONS));
        runtime.put("sms", has(Manifest.permission.SEND_SMS));
        runtime.put("contacts", has(Manifest.permission.READ_CONTACTS));
        runtime.put("agenda", has(Manifest.permission.WRITE_CALENDAR));
        o.put("runtime", runtime);
        JSObject sp = new JSObject();
        for (String s : SPECIAL) sp.put(s, special(s));
        o.put("special", sp);
        return o;
    }

    @PluginMethod
    public void setupStatus(PluginCall call) {
        call.resolve(status());
    }

    /** Toutes les autorisations ordinaires d'un coup (Android les présente à la suite). */
    @PluginMethod
    public void requestRuntime(PluginCall call) {
        ArrayList<String> aliases = new ArrayList<>();
        for (String a : new String[]{"micro", "notifications", "sms", "contacts", "agenda"}) {
            if (a.equals("notifications") && Build.VERSION.SDK_INT < 33) continue;
            if (getPermissionState(a) != PermissionState.GRANTED) aliases.add(a);
        }
        if (aliases.isEmpty()) {
            call.resolve(status());
            return;
        }
        requestPermissionForAliases(aliases.toArray(new String[0]), call, "afterRuntime");
    }

    @PermissionCallback
    private void afterRuntime(PluginCall call) {
        call.resolve(status());
    }

    /** Ouvre l'écran d'Android où l'utilisateur active un accès spécial (Android ne permet pas de le faire seul). */
    @PluginMethod
    public void openSpecial(PluginCall call) {
        String item = call.getString("item", "");
        String pkg = getContext().getPackageName();
        Intent i;
        switch (item) {
            case "controle":
                i = new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS);
                break;
            case "lecture_notifications":
                i = new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS);
                break;
            case "ne_pas_deranger":
                i = new Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS);
                break;
            case "reglages_systeme":
                i = new Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS, Uri.parse("package:" + pkg));
                break;
            case "batterie":
                i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + pkg));
                break;
            default:
                call.reject("Accès inconnu : " + item);
                return;
        }
        try {
            getActivity().startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            call.resolve();
        } catch (Exception e) {
            call.reject("Écran indisponible sur ce téléphone.");
        }
    }

    // ---------------------------------------------------------------- actions en arrière-plan
    private static JSObject text(String t) {
        JSObject o = new JSObject();
        o.put("text", t);
        return o;
    }

    @PluginMethod
    public void act(PluginCall call) {
        String action = call.getString("action", "");
        try {
            switch (action) {
                case "alarme": call.resolve(text(alarm(call))); return;
                case "minuteur": call.resolve(text(timer(call))); return;
                case "lampe": call.resolve(text(torch(call.getBoolean("actif", true)))); return;
                case "ne_pas_deranger": call.resolve(text(dnd(call.getBoolean("actif", true)))); return;
                case "luminosite": call.resolve(text(brightness(call.getInt("valeur", 50)))); return;
                case "agenda": call.resolve(text(event(call))); return;
                default: call.resolve(text("Erreur : action inconnue (" + action + ")."));
            }
        } catch (Exception e) {
            call.resolve(text("Erreur : " + e.getMessage()));
        }
    }

    private String launchSilently(Intent i, String done) {
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        if (i.resolveActivity(getContext().getPackageManager()) == null) return "Erreur : aucune appli Horloge ne gère cette action.";
        getContext().startActivity(i);
        return done;
    }

    private String alarm(PluginCall call) {
        int h = call.getInt("heure", -1), m = call.getInt("minute", 0);
        if (h < 0 || h > 23 || m < 0 || m > 59) return "Erreur : heure invalide.";
        String label = call.getString("libelle", "");
        Intent i = new Intent(AlarmClock.ACTION_SET_ALARM).putExtra(AlarmClock.EXTRA_HOUR, h)
                .putExtra(AlarmClock.EXTRA_MINUTES, m).putExtra(AlarmClock.EXTRA_SKIP_UI, true);
        if (!label.isEmpty()) i.putExtra(AlarmClock.EXTRA_MESSAGE, label);
        JSArray days = call.getArray("jours");
        if (days != null && days.length() > 0) {
            ArrayList<Integer> d = new ArrayList<>();
            String[] names = {"dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"};
            for (int k = 0; k < days.length(); k++) {
                String n = JarvisControlService.norm(days.optString(k));
                for (int j = 0; j < 7; j++) if (names[j].equals(n)) d.add(j + 1);   // Calendar.SUNDAY = 1
            }
            if (!d.isEmpty()) i.putExtra(AlarmClock.EXTRA_DAYS, d);
        }
        return launchSilently(i, String.format(Locale.FRANCE, "Alarme du téléphone réglée à %dh%02d%s.", h, m,
                label.isEmpty() ? "" : " (« " + label + " »)"));
    }

    private String timer(PluginCall call) {
        int s = call.getInt("secondes", 0);
        if (s <= 0 || s > 24 * 3600) return "Erreur : durée invalide.";
        Intent i = new Intent(AlarmClock.ACTION_SET_TIMER).putExtra(AlarmClock.EXTRA_LENGTH, s)
                .putExtra(AlarmClock.EXTRA_SKIP_UI, true);
        String label = call.getString("libelle", "");
        if (!label.isEmpty()) i.putExtra(AlarmClock.EXTRA_MESSAGE, label);
        return launchSilently(i, "Minuteur du téléphone lancé (" + (s >= 60 ? (s / 60) + " min" : s + " s") + ").");
    }

    private String torch(boolean on) throws Exception {
        CameraManager cm = getContext().getSystemService(CameraManager.class);
        for (String id : cm.getCameraIdList()) {
            Boolean flash = cm.getCameraCharacteristics(id).get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
            if (Boolean.TRUE.equals(flash)) {
                cm.setTorchMode(id, on);
                return on ? "Lampe torche allumée." : "Lampe torche éteinte.";
            }
        }
        return "Erreur : pas de flash sur ce téléphone.";
    }

    private String dnd(boolean on) {
        NotificationManager nm = getContext().getSystemService(NotificationManager.class);
        if (!nm.isNotificationPolicyAccessGranted()) return "Accès « Ne pas déranger » non autorisé : l'utilisateur doit "
                + "l'activer (Réglages ⋮ de Jarvis → Tout activer).";
        nm.setInterruptionFilter(on ? NotificationManager.INTERRUPTION_FILTER_PRIORITY : NotificationManager.INTERRUPTION_FILTER_ALL);
        return on ? "Mode Ne pas déranger activé." : "Mode Ne pas déranger désactivé.";
    }

    private String brightness(int pct) {
        if (!Settings.System.canWrite(getContext())) return "Accès aux réglages système non autorisé : l'utilisateur doit "
                + "l'activer (Réglages ⋮ de Jarvis → Tout activer).";
        pct = Math.max(1, Math.min(pct, 100));
        ContentResolver cr = getContext().getContentResolver();
        Settings.System.putInt(cr, Settings.System.SCREEN_BRIGHTNESS_MODE, Settings.System.SCREEN_BRIGHTNESS_MODE_MANUAL);
        Settings.System.putInt(cr, Settings.System.SCREEN_BRIGHTNESS, Math.round(pct * 255f / 100f));
        return "Luminosité réglée à " + pct + " %.";
    }

    private String event(PluginCall call) throws Exception {
        if (!has(Manifest.permission.WRITE_CALENDAR)) return "Accès à l'agenda non autorisé : l'utilisateur doit "
                + "l'activer (Réglages ⋮ de Jarvis → Tout activer).";
        String title = call.getString("titre", "").trim();
        String start = call.getString("debut", "").trim();
        if (title.isEmpty() || start.isEmpty()) return "Erreur : il faut un titre et une date de début (AAAA-MM-JJ HH:MM).";
        SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.FRANCE);
        f.setLenient(false);
        Date d = f.parse(start);
        int minutes = Math.max(5, Math.min(call.getInt("duree_minutes", 60), 24 * 60));
        long calId = -1;
        ContentResolver cr = getContext().getContentResolver();
        try (Cursor c = cr.query(CalendarContract.Calendars.CONTENT_URI,
                new String[]{CalendarContract.Calendars._ID, CalendarContract.Calendars.IS_PRIMARY, CalendarContract.Calendars.CALENDAR_ACCESS_LEVEL},
                CalendarContract.Calendars.VISIBLE + "=1", null, null)) {
            while (c != null && c.moveToNext()) {
                if (c.getInt(2) < CalendarContract.Calendars.CAL_ACCESS_CONTRIBUTOR) continue;
                if (calId < 0 || c.getInt(1) == 1) calId = c.getLong(0);
                if (c.getInt(1) == 1) break;
            }
        }
        if (calId < 0) return "Erreur : aucun agenda modifiable sur ce téléphone.";
        ContentValues v = new ContentValues();
        v.put(CalendarContract.Events.CALENDAR_ID, calId);
        v.put(CalendarContract.Events.TITLE, title);
        v.put(CalendarContract.Events.DTSTART, d.getTime());
        v.put(CalendarContract.Events.DTEND, d.getTime() + minutes * 60_000L);
        v.put(CalendarContract.Events.EVENT_TIMEZONE, TimeZone.getDefault().getID());
        String place = call.getString("lieu", "");
        if (!place.isEmpty()) v.put(CalendarContract.Events.EVENT_LOCATION, place);
        Uri u = cr.insert(CalendarContract.Events.CONTENT_URI, v);
        if (u == null) return "Erreur : l'agenda a refusé l'événement.";
        Calendar cal = Calendar.getInstance();
        cal.setTime(d);
        return String.format(Locale.FRANCE, "Événement « %s » ajouté à l'agenda du téléphone le %02d/%02d à %dh%02d (%d min).",
                title, cal.get(Calendar.DAY_OF_MONTH), cal.get(Calendar.MONTH) + 1, cal.get(Calendar.HOUR_OF_DAY),
                cal.get(Calendar.MINUTE), minutes);
    }
}
