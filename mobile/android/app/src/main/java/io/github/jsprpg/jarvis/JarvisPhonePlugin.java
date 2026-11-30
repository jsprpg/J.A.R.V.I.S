package io.github.jsprpg.jarvis;

import android.Manifest;
import android.content.ClipData;
import android.content.ComponentName;
import android.content.ContentResolver;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Parcelable;
import android.provider.OpenableColumns;
import android.provider.Settings;

import androidx.core.app.NotificationManagerCompat;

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
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.Set;

/**
 * Le téléphone au service de Jarvis :
 * - veille appli fermée (notifications des minuteurs et annonces, voir JarvisLiveService) ;
 * - « Partager vers Jarvis » : texte, lien ou fichiers reçus d'une autre appli, remis à l'interface ;
 * - lecture des dernières notifications reçues (avec l'accord de l'utilisateur, voir JarvisNotificationListener).
 */
@CapacitorPlugin(name = "JarvisPhone",
        permissions = { @Permission(alias = "notifications", strings = { Manifest.permission.POST_NOTIFICATIONS }) })
public class JarvisPhonePlugin extends Plugin {
    private static final long MAX_SHARE = 200L * 1024 * 1024;     // au-delà, le fichier n'est pas recopié

    @Override
    public void load() {
        handleShare(getActivity().getIntent());
    }

    @Override
    protected void handleOnNewIntent(Intent intent) {
        super.handleOnNewIntent(intent);
        handleShare(intent);
    }

    // ---------------------------------------------------------------- veille appli fermée
    private boolean notificationsAllowed() {
        return NotificationManagerCompat.from(getContext()).areNotificationsEnabled();
    }

    @PluginMethod
    public void setLiveNotifications(PluginCall call) {
        boolean on = call.getBoolean("enabled", false);
        if (on && Build.VERSION.SDK_INT >= 33 && getPermissionState("notifications") != PermissionState.GRANTED) {
            requestPermissionForAlias("notifications", call, "liveAfterPermission");
            return;
        }
        applyLive(call);
    }

    @PermissionCallback
    private void liveAfterPermission(PluginCall call) {
        applyLive(call);
    }

    private void applyLive(PluginCall call) {
        boolean on = call.getBoolean("enabled", false) && notificationsAllowed();
        JarvisLiveService.configure(getContext(), on, call.getString("server"), call.getString("token"));
        JSObject res = new JSObject();
        res.put("enabled", on);
        res.put("allowed", notificationsAllowed());
        call.resolve(res);
    }

    @PluginMethod
    public void liveStatus(PluginCall call) {
        JSObject res = new JSObject();
        res.put("enabled", JarvisLiveService.configured(getContext()));
        res.put("allowed", notificationsAllowed());
        call.resolve(res);
    }

    // ---------------------------------------------------------------- lecture des notifications
    @PluginMethod
    public void notificationAccess(PluginCall call) {
        JSObject res = new JSObject();
        res.put("granted", JarvisNotificationListener.granted(getContext()));
        call.resolve(res);
    }

    @PluginMethod
    public void openNotificationAccess(PluginCall call) {
        Intent i;
        if (Build.VERSION.SDK_INT >= 30) {
            i = new Intent(Settings.ACTION_NOTIFICATION_LISTENER_DETAIL_SETTINGS);
            i.putExtra(Settings.EXTRA_NOTIFICATION_LISTENER_COMPONENT_NAME,
                    new ComponentName(getContext(), JarvisNotificationListener.class).flattenToString());
        } else {
            i = new Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS");
        }
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        try {
            getActivity().startActivity(i);
        } catch (Exception e) {                       // écran détaillé absent sur certains téléphones : la liste
            getActivity().startActivity(new Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS")
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        }
        call.resolve();
    }

    @PluginMethod
    public void recentNotifications(PluginCall call) {
        JSObject res = new JSObject();
        boolean granted = JarvisNotificationListener.granted(getContext());
        res.put("granted", granted);
        String app = JarvisAppsPlugin.norm(call.getString("app", ""));
        String contact = JarvisAppsPlugin.norm(call.getString("contact", ""));
        int limit = Math.max(1, Math.min(call.getInt("limit", 15), JarvisNotificationListener.MAX));
        JSArray arr = new JSArray();
        if (granted) {
            for (JarvisNotificationListener.Item it : JarvisNotificationListener.recent()) {
                if (!app.isEmpty() && !JarvisAppsPlugin.norm(it.app).contains(app) && !it.pkg.toLowerCase().contains(app.replace(" ", ""))) continue;
                if (!contact.isEmpty() && !JarvisAppsPlugin.norm(it.title).contains(contact) && !JarvisAppsPlugin.norm(it.text).contains(contact)) continue;
                JSObject o = new JSObject();
                o.put("app", it.app);
                o.put("title", it.title);
                o.put("text", it.text);
                o.put("time", it.time);
                arr.put(o);
                if (arr.length() >= limit) break;
            }
        }
        res.put("items", arr);
        call.resolve(res);
    }

    // ---------------------------------------------------------------- « Partager vers Jarvis »
    private void handleShare(Intent intent) {
        if (intent == null) return;
        String action = intent.getAction();
        if (!Intent.ACTION_SEND.equals(action) && !Intent.ACTION_SEND_MULTIPLE.equals(action)) return;
        // traité une seule fois (l'activité peut être recréée avec le même intent)
        getActivity().setIntent(new Intent(Intent.ACTION_MAIN));
        CharSequence text = intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
        Set<Uri> uris = new LinkedHashSet<>();
        if (Intent.ACTION_SEND.equals(action)) {
            Parcelable p = intent.getParcelableExtra(Intent.EXTRA_STREAM);
            if (p instanceof Uri) uris.add((Uri) p);
        } else {
            ArrayList<Parcelable> list = intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (list != null) for (Parcelable p : list) if (p instanceof Uri) uris.add((Uri) p);
        }
        ClipData clip = intent.getClipData();
        if (uris.isEmpty() && clip != null) {
            for (int k = 0; k < clip.getItemCount(); k++) if (clip.getItemAt(k).getUri() != null) uris.add(clip.getItemAt(k).getUri());
        }
        final String shared = text == null ? "" : text.toString().trim();
        // recopie en arrière-plan (un PDF ou une vidéo peut être gros) dans le cache de l'appli
        new Thread(() -> {
            JSObject data = new JSObject();
            data.put("text", shared);
            JSArray files = new JSArray();
            JSArray refused = new JSArray();
            File dir = new File(getContext().getCacheDir(), "shared");
            cleanShared(dir);
            dir.mkdirs();
            int n = 0;
            for (Uri u : uris) {
                JSObject f = copyShared(u, dir, n++);
                if (f != null && f.has("path")) files.put(f);
                else refused.put(f != null ? f.getString("name") : "fichier");
            }
            data.put("files", files);
            data.put("refused", refused);
            if (!shared.isEmpty() || files.length() > 0 || refused.length() > 0) notifyListeners("shared", data, true);
        }, "jarvis-share").start();
    }

    private static void cleanShared(File dir) {
        File[] old = dir.listFiles();
        if (old == null) return;
        long limit = System.currentTimeMillis() - 3600_000L;       // les envois en cours restent
        for (File f : old) if (f.lastModified() < limit) f.delete();
    }

    private JSObject copyShared(Uri uri, File dir, int n) {
        // seulement des documents d'autres applis : jamais un fichier interne de Jarvis (jeton, réglages…)
        if (!ContentResolver.SCHEME_CONTENT.equals(uri.getScheme())) return null;
        String auth = uri.getAuthority() == null ? "" : uri.getAuthority();
        if (auth.startsWith(getContext().getPackageName())) return null;
        ContentResolver cr = getContext().getContentResolver();
        String name = null;
        long size = -1;
        try (Cursor c = cr.query(uri, new String[] { OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE }, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                int i = c.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                int j = c.getColumnIndex(OpenableColumns.SIZE);
                if (i >= 0) name = c.getString(i);
                if (j >= 0 && !c.isNull(j)) size = c.getLong(j);
            }
        } catch (Exception ignored) {
        }
        String type = cr.getType(uri);
        if (name == null || name.trim().isEmpty()) {
            String ext = type == null ? "" : android.webkit.MimeTypeMap.getSingleton().getExtensionFromMimeType(type);
            name = "partage-" + (n + 1) + (ext == null || ext.isEmpty() ? "" : "." + ext);
        }
        name = name.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1f]", "_");
        JSObject f = new JSObject();
        f.put("name", name);
        if (size > MAX_SHARE) return f;
        File out = new File(dir, System.currentTimeMillis() + "-" + n + "-" + name);
        long total = 0;
        try (InputStream in = cr.openInputStream(uri); OutputStream o = new FileOutputStream(out)) {
            if (in == null) return f;
            byte[] buf = new byte[65536];
            int r;
            while ((r = in.read(buf)) > 0) {
                total += r;
                if (total > MAX_SHARE) throw new java.io.IOException("trop gros");
                o.write(buf, 0, r);
            }
        } catch (Exception e) {
            out.delete();
            return f;
        }
        f.put("path", out.getAbsolutePath());
        f.put("type", type == null ? "" : type);
        f.put("size", total);
        return f;
    }

    @PluginMethod
    public void forgetShared(PluginCall call) {
        String path = call.getString("path", "");
        File dir = new File(getContext().getCacheDir(), "shared");
        File f = new File(path);
        if (f.getParentFile() != null && f.getParentFile().getAbsolutePath().equals(dir.getAbsolutePath())) f.delete();
        call.resolve();
    }
}
