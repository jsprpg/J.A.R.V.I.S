package io.github.jsprpg.jarvis;

import android.app.Notification;
import android.app.Person;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Parcelable;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;

import androidx.core.app.NotificationManagerCompat;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.Iterator;
import java.util.LinkedList;
import java.util.List;

/**
 * Lecture des notifications reçues, avec l'accord explicite de l'utilisateur (écran Android « Accès aux
 * notifications »). Seules les 50 dernières sont gardées, en mémoire : rien n'est écrit sur le disque ni envoyé
 * tant que Jarvis ne les lit pas à la demande de l'utilisateur. Lecture seule : Jarvis n'y répond jamais.
 */
public class JarvisNotificationListener extends NotificationListenerService {
    static final int MAX = 50;

    static class Item {
        String key, pkg, app, title, text;
        long time;
    }

    private static final LinkedList<Item> items = new LinkedList<>();

    static boolean granted(Context c) {
        return NotificationManagerCompat.getEnabledListenerPackages(c).contains(c.getPackageName());
    }

    /** Les dernières notifications, de la plus récente à la plus ancienne. */
    static synchronized List<Item> recent() {
        return new ArrayList<>(items);
    }

    private static synchronized void remember(Item it) {
        // même notification mise à jour avec le même texte : on ne la garde qu'une fois
        for (Iterator<Item> i = items.iterator(); i.hasNext(); ) {
            Item o = i.next();
            if (o.key.equals(it.key) && o.text.equals(it.text) && o.title.equals(it.title)) i.remove();
        }
        items.addFirst(it);
        while (items.size() > MAX) items.removeLast();
    }

    private static String str(Bundle b, String k) {
        CharSequence cs = b.getCharSequence(k);
        return cs == null ? "" : cs.toString().trim();
    }

    /** Les 5 derniers messages d'une notification de discussion, « Auteur : texte » (vide sinon). */
    private static String conversation(Bundle x) {
        Parcelable[] msgs = x.getParcelableArray(Notification.EXTRA_MESSAGES);
        if (msgs == null || msgs.length < 2) return "";
        StringBuilder sb = new StringBuilder();
        for (int k = Math.max(0, msgs.length - 5); k < msgs.length; k++) {
            if (!(msgs[k] instanceof Bundle)) continue;
            Bundle m = (Bundle) msgs[k];
            CharSequence text = m.getCharSequence("text");
            if (text == null) continue;
            CharSequence who = m.getCharSequence("sender");
            if (who == null && Build.VERSION.SDK_INT >= 28) {
                Person p = m.getParcelable("sender_person");
                if (p != null) who = p.getName();
            }
            if (sb.length() > 0) sb.append(" / ");
            sb.append(who == null ? "" : who + " : ").append(text);
        }
        return sb.toString().trim();
    }

    private Item read(StatusBarNotification sbn) {
        Notification n = sbn.getNotification();
        if (n == null || sbn.getPackageName().equals(getPackageName())) return null;
        if ((n.flags & (Notification.FLAG_ONGOING_EVENT | Notification.FLAG_GROUP_SUMMARY | Notification.FLAG_FOREGROUND_SERVICE)) != 0) {
            return null;     // lecture en cours, téléchargements, résumés de groupe : pas des messages
        }
        Bundle x = n.extras;
        if (x == null) return null;
        Item it = new Item();
        it.key = sbn.getKey();
        it.pkg = sbn.getPackageName();
        it.time = sbn.getPostTime();
        it.title = str(x, Notification.EXTRA_TITLE);
        String conv = str(x, Notification.EXTRA_CONVERSATION_TITLE);
        if (!conv.isEmpty() && !it.title.contains(conv)) it.title = conv + " · " + it.title;
        it.text = str(x, Notification.EXTRA_BIG_TEXT);
        if (it.text.isEmpty()) it.text = str(x, Notification.EXTRA_TEXT);
        String thread = conversation(x);
        if (!thread.isEmpty()) {          // discussion (WhatsApp, Messages…) : ses derniers messages, avec l'auteur
            it.text = thread;
            if (!conv.isEmpty()) it.title = conv;
        }
        if (it.title.isEmpty() && it.text.isEmpty()) return null;
        if (it.text.length() > 600) it.text = it.text.substring(0, 600) + "…";
        PackageManager pm = getPackageManager();
        try {
            ApplicationInfo ai = pm.getApplicationInfo(it.pkg, 0);
            it.app = pm.getApplicationLabel(ai).toString();
        } catch (Exception e) {
            it.app = it.pkg;
        }
        return it;
    }

    @Override
    public void onListenerConnected() {
        // au (re)démarrage : celles encore affichées dans le volet, de la plus ancienne à la plus récente
        try {
            StatusBarNotification[] active = getActiveNotifications();
            if (active == null) return;
            Arrays.sort(active, Comparator.comparingLong(StatusBarNotification::getPostTime));
            for (StatusBarNotification sbn : active) {
                Item it = read(sbn);
                if (it != null) remember(it);
            }
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        Item it = read(sbn);
        if (it != null) remember(it);
    }
}
