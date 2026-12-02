package io.github.jsprpg.jarvis;

import android.os.Bundle;
import android.view.ViewGroup;
import android.webkit.WebView;

import androidx.activity.OnBackPressedCallback;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    /** L'appli est à l'écran : c'est elle qui sonne et parle, la veille ne notifie pas (pas de doublon). */
    static volatile boolean visible = false;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(JarvisAppsPlugin.class);      // applis externes : liens, ouverture, lecture en cours
        registerPlugin(JarvisPhonePlugin.class);     // veille appli fermée, partage vers Jarvis, notifications reçues
        registerPlugin(JarvisAssistPlugin.class);    // « Hey Jarvis », contrôle des applis
        registerPlugin(JarvisSmsPlugin.class);       // SMS mains libres (option)
        registerPlugin(JarvisDevicePlugin.class);    // tout activer en une fois, actions en arrière-plan
        super.onCreate(savedInstanceState);
        // Android 15 (affichage bord à bord) : marges des barres système ET du clavier, pour que la zone de saisie
        // reste visible au-dessus du clavier (le gestionnaire de Capacitor ne compte pas le clavier).
        WebView wv = getBridge().getWebView();
        ViewCompat.setOnApplyWindowInsetsListener(wv, (v, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            Insets ime = insets.getInsets(WindowInsetsCompat.Type.ime());
            ViewGroup.MarginLayoutParams mlp = (ViewGroup.MarginLayoutParams) v.getLayoutParams();
            mlp.leftMargin = bars.left;
            mlp.rightMargin = bars.right;
            mlp.topMargin = bars.top;
            mlp.bottomMargin = Math.max(bars.bottom, ime.bottom);
            v.setLayoutParams(mlp);
            return WindowInsetsCompat.CONSUMED;
        });
        // bouton Retour : l'interface ferme d'abord l'onglet ou les réglages ouverts (historique de la page)
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (wv.canGoBack()) {
                    wv.goBack();
                } else {
                    setEnabled(false);
                    getOnBackPressedDispatcher().onBackPressed();
                    setEnabled(true);
                }
            }
        });
    }

    @Override
    public void onStart() {
        super.onStart();
        visible = true;
        JarvisLiveService.start(this);               // relance la veille si Android l'a arrêtée
        JarvisWakeService.startIfEnabled(this);      // « Hey Jarvis » : Android ne l'autorise qu'appli ouverte
    }

    @Override
    public void onStop() {
        visible = false;
        super.onStop();
    }
}
