package io.github.jsprpg.jarvis;

import java.nio.FloatBuffer;
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Iterator;

import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtException;
import ai.onnxruntime.OrtSession;

/**
 * Détection de « Hey Jarvis » sur le téléphone : les mêmes modèles openWakeWord que le logiciel PC
 * (mel-spectrogramme → embedding « speech_embedding » de Google → modèle hey_jarvis), exécutés avec onnxruntime.
 *
 * Le son arrive par blocs de 80 ms (1280 échantillons à 16 kHz, mono, 16 bits). Pour chaque bloc :
 * mel-spectrogramme des 1760 derniers échantillons (≈ 8 trames de 32 bandes), embedding des 76 dernières
 * trames (96 valeurs), score du modèle sur les 16 derniers embeddings (≈ 1,3 s de parole).
 * Vérifié contre openWakeWord (Python) : mêmes scores sur les mêmes enregistrements.
 * Aucun son n'est enregistré ni envoyé : tout se passe dans le téléphone.
 */
public final class WakeWordDetector implements AutoCloseable {
    public static final int RATE = 16000;
    public static final int CHUNK = 1280;
    private static final int RAW = CHUNK + 160 * 3;
    private static final int BANDS = 32, WINDOW = 76, MEL_KEEP = 120, FEATURES = 16, EMB = 96;

    private final OrtEnvironment env;
    private final OrtSession mel, emb, wake;
    private final String melIn, embIn, wakeIn;
    private final float[] raw = new float[RAW];
    private int rawFill = 0;
    private final ArrayDeque<float[]> mels = new ArrayDeque<>();
    private final ArrayDeque<float[]> feats = new ArrayDeque<>();

    public WakeWordDetector(byte[] melModel, byte[] embModel, byte[] wakeModel) throws OrtException {
        env = OrtEnvironment.getEnvironment();
        OrtSession.SessionOptions o = new OrtSession.SessionOptions();
        o.setIntraOpNumThreads(1);                 // sobre : un seul cœur, en continu
        mel = env.createSession(melModel, o);
        emb = env.createSession(embModel, o);
        wake = env.createSession(wakeModel, o);
        melIn = first(mel.getInputNames().iterator());
        embIn = first(emb.getInputNames().iterator());
        wakeIn = first(wake.getInputNames().iterator());
        reset();
    }

    private static String first(Iterator<String> it) {
        return it.next();
    }

    /** Remet les mémoires à zéro (après une détection, pour ne pas redéclencher sur la même phrase). */
    public void reset() {
        rawFill = 0;
        mels.clear();
        for (int i = 0; i < WINDOW; i++) {
            float[] row = new float[BANDS];
            java.util.Arrays.fill(row, 1f);
            mels.add(row);
        }
        feats.clear();
    }

    /** Ajoute 1280 échantillons et renvoie le score de « Hey Jarvis » (0 à 1). */
    public float process(short[] pcm) throws OrtException {
        if (pcm.length != CHUNK) throw new IllegalArgumentException("blocs de " + CHUNK + " échantillons");
        System.arraycopy(raw, CHUNK, raw, 0, RAW - CHUNK);
        for (int i = 0; i < CHUNK; i++) raw[RAW - CHUNK + i] = pcm[i];
        rawFill = Math.min(RAW, rawFill + CHUNK);
        if (rawFill < RAW) return 0f;

        try (OnnxTensor in = OnnxTensor.createTensor(env, FloatBuffer.wrap(raw), new long[]{1, RAW});
             OrtSession.Result r = mel.run(Collections.singletonMap(melIn, in))) {
            OnnxTensor out = (OnnxTensor) r.get(0);
            long[] shape = out.getInfo().getShape();
            int frames = (int) shape[shape.length - 2];
            FloatBuffer fb = out.getFloatBuffer();
            for (int f = 0; f < frames; f++) {
                float[] row = new float[BANDS];
                for (int b = 0; b < BANDS; b++) row[b] = fb.get(f * BANDS + b) / 10f + 2f;
                mels.add(row);
            }
        }
        while (mels.size() > MEL_KEEP) mels.removeFirst();

        float[] window = new float[WINDOW * BANDS];
        int skip = mels.size() - WINDOW, i = 0, k = 0;
        for (float[] row : mels) {
            if (i++ < skip) continue;
            System.arraycopy(row, 0, window, k, BANDS);
            k += BANDS;
        }
        try (OnnxTensor in = OnnxTensor.createTensor(env, FloatBuffer.wrap(window), new long[]{1, WINDOW, BANDS, 1});
             OrtSession.Result r = emb.run(Collections.singletonMap(embIn, in))) {
            FloatBuffer fb = ((OnnxTensor) r.get(0)).getFloatBuffer();
            float[] e = new float[EMB];
            fb.get(e);
            feats.add(e);
        }
        while (feats.size() > FEATURES) feats.removeFirst();
        if (feats.size() < FEATURES) return 0f;

        float[] x = new float[FEATURES * EMB];
        k = 0;
        for (float[] e : feats) {
            System.arraycopy(e, 0, x, k, EMB);
            k += EMB;
        }
        try (OnnxTensor in = OnnxTensor.createTensor(env, FloatBuffer.wrap(x), new long[]{1, FEATURES, EMB});
             OrtSession.Result r = wake.run(Collections.singletonMap(wakeIn, in))) {
            return ((OnnxTensor) r.get(0)).getFloatBuffer().get(0);
        }
    }

    @Override
    public void close() {
        for (OrtSession s : new OrtSession[]{mel, emb, wake}) {
            try {
                s.close();
            } catch (OrtException ignored) {
            }
        }
    }
}
