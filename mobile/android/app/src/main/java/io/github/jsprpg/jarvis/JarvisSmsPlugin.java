package io.github.jsprpg.jarvis;

import android.Manifest;
import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.os.Build;
import android.provider.ContactsContract;
import android.telephony.SmsManager;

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

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Envoi de SMS mains libres (option désactivée par défaut) : quand l'utilisateur demande « envoie à Paul que
 * j'arrive », Jarvis envoie le SMS directement, sans appui sur « Envoyer » — pratique en voiture avec un kit mains
 * libres. Le message passe par le système Android : il apparaît dans l'appli Messages comme un SMS envoyé.
 *
 * Garde-fous côté téléphone : option à activer par l'utilisateur (avec les autorisations SMS et contacts), contact
 * ambigu ou inconnu → pas d'envoi (Jarvis demande), numéros courts / surtaxés refusés, 3 SMS au plus par minute.
 * Le serveur vérifie en plus que c'est bien l'utilisateur qui a demandé l'envoi dans sa question.
 */
@CapacitorPlugin(name = "JarvisSms",
        permissions = { @Permission(alias = "sms", strings = { Manifest.permission.SEND_SMS, Manifest.permission.READ_CONTACTS }) })
public class JarvisSmsPlugin extends Plugin {
    private static final String PREFS = "jarvis_sms";
    private static final String ACTION_SENT = "io.github.jsprpg.jarvis.SMS_SENT";
    private static final int MAX_PER_MINUTE = 3;
    private final List<Long> sentAt = new ArrayList<>();
    private static final AtomicInteger REQ = new AtomicInteger(100);

    private SharedPreferences prefs() {
        return getContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    private boolean granted(String perm) {
        return ContextCompat.checkSelfPermission(getContext(), perm) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean ready() {
        return prefs().getBoolean("enabled", false) && granted(Manifest.permission.SEND_SMS)
                && granted(Manifest.permission.READ_CONTACTS)
                && getContext().getPackageManager().hasSystemFeature(PackageManager.FEATURE_TELEPHONY_MESSAGING);
    }

    private JSObject state() {
        JSObject o = new JSObject();
        o.put("enabled", ready());
        o.put("telephony", getContext().getPackageManager().hasSystemFeature(PackageManager.FEATURE_TELEPHONY_MESSAGING));
        return o;
    }

    @PluginMethod
    public void smsStatus(PluginCall call) {
        call.resolve(state());
    }

    @PluginMethod
    public void smsSet(PluginCall call) {
        boolean on = call.getBoolean("enabled", false);
        if (on && getPermissionState("sms") != PermissionState.GRANTED) {
            requestPermissionForAlias("sms", call, "afterPermission");
            return;
        }
        prefs().edit().putBoolean("enabled", on).apply();
        call.resolve(state());
    }

    @PermissionCallback
    private void afterPermission(PluginCall call) {
        boolean ok = getPermissionState("sms") == PermissionState.GRANTED;
        prefs().edit().putBoolean("enabled", ok && call.getBoolean("enabled", false)).apply();
        call.resolve(state());
    }

    // ---------------------------------------------------------------- contacts
    private static String digits(String s) {
        StringBuilder b = new StringBuilder();
        for (char c : s.toCharArray()) if (Character.isDigit(c) || (c == '+' && b.length() == 0)) b.append(c);
        return b.toString();
    }

    /** Contacts dont le nom correspond : nom affiché → numéro (mobile de préférence). */
    private Map<String, String> findContacts(String name) {
        Map<String, String> out = new LinkedHashMap<>();
        String want = JarvisControlService.norm(name);
        try (Cursor c = getContext().getContentResolver().query(ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                new String[]{ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, ContactsContract.CommonDataKinds.Phone.NUMBER,
                        ContactsContract.CommonDataKinds.Phone.TYPE}, null, null, null)) {
            if (c == null) return out;
            Map<String, String> exact = new LinkedHashMap<>(), partial = new LinkedHashMap<>();
            while (c.moveToNext()) {
                String display = c.getString(0), number = c.getString(1);
                if (display == null || number == null) continue;
                String n = JarvisControlService.norm(display);
                boolean mobile = c.getInt(2) == ContactsContract.CommonDataKinds.Phone.TYPE_MOBILE;
                Map<String, String> target = n.equals(want) ? exact
                        : (n.startsWith(want + " ") || n.endsWith(" " + want) || n.contains(" " + want + " ")) ? partial : null;
                if (target == null) continue;
                if (!target.containsKey(display) || mobile) target.put(display, number);
            }
            out.putAll(exact.isEmpty() ? partial : exact);
        }
        return out;
    }

    // ---------------------------------------------------------------- envoi
    private static JSObject text(String t) {
        JSObject o = new JSObject();
        o.put("text", t);
        return o;
    }

    @PluginMethod
    public void smsSend(PluginCall call) {
        if (!ready()) {
            call.resolve(text("L'envoi direct de SMS n'est pas activé sur ce téléphone : prépare le message avec "
                    + "app_action (service sms) pour que l'utilisateur appuie sur Envoyer."));
            return;
        }
        String to = call.getString("destinataire", "").trim();
        String body = call.getString("texte", "").trim();
        if (to.isEmpty() || body.isEmpty()) {
            call.resolve(text("Erreur : il faut un destinataire et le texte du message."));
            return;
        }
        long now = System.currentTimeMillis();
        sentAt.removeIf(t -> now - t > 60_000);
        if (sentAt.size() >= MAX_PER_MINUTE) {
            call.resolve(text("Refusé : déjà " + MAX_PER_MINUTE + " SMS envoyés dans la dernière minute."));
            return;
        }
        String number, who;
        String d = digits(to);
        if (d.replace("+", "").length() >= 8 && to.replaceAll("[\\d\\s+().-]", "").isEmpty()) {
            number = d;
            who = d;
        } else {
            Map<String, String> found = findContacts(to);
            if (found.isEmpty()) {
                call.resolve(text("Aucun contact « " + to + " » sur ce téléphone : demande à l'utilisateur le nom exact "
                        + "ou le numéro. Rien n'a été envoyé."));
                return;
            }
            if (found.size() > 1) {
                call.resolve(text("Plusieurs contacts correspondent (" + String.join(", ", found.keySet())
                        + ") : demande à l'utilisateur lequel. Rien n'a été envoyé."));
                return;
            }
            Map.Entry<String, String> e = found.entrySet().iterator().next();
            who = e.getKey();
            number = digits(e.getValue());
        }
        if (number.replace("+", "").length() < 8) {
            call.resolve(text("Refusé : numéro court ou surtaxé (" + number + "). Rien n'a été envoyé."));
            return;
        }
        send(call, who, number, body);
    }

    private void send(PluginCall call, String who, String number, String body) {
        SmsManager sms = Build.VERSION.SDK_INT >= 31 ? getContext().getSystemService(SmsManager.class) : SmsManager.getDefault();
        ArrayList<String> parts = sms.divideMessage(body);
        String action = ACTION_SENT + "." + REQ.incrementAndGet();
        ArrayList<PendingIntent> sent = new ArrayList<>();
        for (int i = 0; i < parts.size(); i++) {
            sent.add(PendingIntent.getBroadcast(getContext(), REQ.incrementAndGet(),
                    new Intent(action).setPackage(getContext().getPackageName()), PendingIntent.FLAG_IMMUTABLE));
        }
        final int[] pending = {parts.size()};
        final boolean[] failed = {false}, done = {false};
        BroadcastReceiver rx = new BroadcastReceiver() {
            @Override
            public void onReceive(Context c, Intent i) {
                if (getResultCode() != Activity.RESULT_OK) failed[0] = true;
                if (--pending[0] > 0 || done[0]) return;
                done[0] = true;
                try {
                    getContext().unregisterReceiver(this);
                } catch (Exception ignored) {
                }
                call.resolve(text(failed[0] ? "Erreur : l'opérateur n'a pas accepté le SMS pour " + who + "."
                        : "SMS envoyé à " + who + " (" + number + ") : « " + body + " »."));
            }
        };
        ContextCompat.registerReceiver(getContext(), rx, new IntentFilter(action), ContextCompat.RECEIVER_NOT_EXPORTED);
        try {
            sentAt.add(System.currentTimeMillis());
            sms.sendMultipartTextMessage(number, null, parts, sent, null);
        } catch (Exception e) {
            done[0] = true;
            try {
                getContext().unregisterReceiver(rx);
            } catch (Exception ignored) {
            }
            call.resolve(text("Erreur : envoi impossible (" + e.getMessage() + ")."));
            return;
        }
        // pas de réponse de l'opérateur au bout de 20 s : on le dit honnêtement
        new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(() -> {
            if (done[0]) return;
            done[0] = true;
            try {
                getContext().unregisterReceiver(rx);
            } catch (Exception ignored) {
            }
            call.resolve(text("SMS confié au téléphone pour " + who + " (" + number + "), sans confirmation de "
                    + "l'opérateur pour l'instant."));
        }, 20_000);
    }
}
