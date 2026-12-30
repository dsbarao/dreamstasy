package io.github.dsbarao.dreamstasy;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.content.pm.PackageInstaller;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Procura, baixa e instala versoes novas do proprio app, publicadas nas Releases do projeto e anunciadas em pagina/app.json.
 * Nada e baixado antes de a pessoa aceitar. O Android so instala por cima se a assinatura for a mesma deste app.
 */
@SuppressWarnings("deprecation")
final class Atualizacao {
    private static final int LIMITE = 100 << 20;
    private static final long UM_DIA = 24 * 3600 * 1000L;
    private static final String RESPOSTA = "io.github.dsbarao.dreamstasy.INSTALACAO";

    private final Activity tela;
    private final Consumer<String> js;
    private final SharedPreferences guardado;
    private final ExecutorService fio = Executors.newSingleThreadExecutor();
    private volatile JSONObject nova;
    private volatile int sessao = -1;
    private boolean perguntando;             // a pergunta do Android esta (ou estava) na frente do app

    private final BroadcastReceiver resposta = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) {
            if (i.getIntExtra(PackageInstaller.EXTRA_SESSION_ID, -1) != sessao) return;      // tentativa antiga, ja abandonada
            int s = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
            perguntando = s == PackageInstaller.STATUS_PENDING_USER_ACTION;
            if (s == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                Intent pergunta = i.getParcelableExtra(Intent.EXTRA_INTENT);
                if (pergunta != null) tela.startActivity(pergunta);
            } else if (s == PackageInstaller.STATUS_FAILURE_ABORTED) parou("A instalação foi cancelada. Você pode tentar de novo quando quiser");
            else if (s == PackageInstaller.STATUS_FAILURE_STORAGE) parou("Falta espaço no celular para atualizar");
            else if (s != PackageInstaller.STATUS_SUCCESS) parou("O Android não aceitou a instalação. A versão atual continua funcionando");
        }
    };

    @SuppressLint("UnspecifiedRegisterReceiverFlag")
    Atualizacao(Activity tela, Consumer<String> js) {
        this.tela = tela;
        this.js = js;
        guardado = tela.getSharedPreferences("dreamstasy", Context.MODE_PRIVATE);
        IntentFilter f = new IntentFilter(RESPOSTA);
        if (Build.VERSION.SDK_INT >= 33) tela.registerReceiver(resposta, f, Context.RECEIVER_NOT_EXPORTED);
        else tela.registerReceiver(resposta, f);
        fio.execute(() -> { apk().delete(); });       // sobra de uma atualizacao anterior
    }

    /** O app voltou para a frente. Se a pergunta do Android sumiu sem resposta, libera os botoes. */
    void voltou() {
        if (perguntando) new Handler(Looper.getMainLooper()).postDelayed(() -> {
            if (perguntando && tela.hasWindowFocus()) {
                perguntando = false;
                parou("Faltou confirmar a instalação. Toque em atualizar para tentar de novo");
            }
        }, 2500);
    }

    void encerra() {
        fio.shutdownNow();
        tela.unregisterReceiver(resposta);
    }

    private File apk() {
        return new File(tela.getCacheDir(), "nova.apk");
    }

    private PackageInfo eu() {
        try {
            return tela.getPackageManager().getPackageInfo(tela.getPackageName(), 0);
        } catch (PackageManager.NameNotFoundException e) {
            throw new IllegalStateException(e);
        }
    }

    String nomeAtual() {
        return eu().versionName;
    }

    // ---------- procurar ----------

    void procura() {
        if (!fio.isShutdown()) fio.execute(() -> {
            JSONObject r = new JSONObject();
            try {
                JSONObject v = le();
                int numero = v.getInt("versao");
                nova = null;
                if (numero > eu().versionCode) {
                    JSONArray novidades = v.optJSONArray("novidades");
                    nova = v;
                    r.put("nova", new JSONObject().put("nome", v.getString("nome")).put("tamanho", v.getLong("tamanho"))
                            .put("novidades", novidades == null ? new JSONArray() : novidades));
                    r.put("avisar", guardado.getInt("depois_versao", 0) != numero || agora() > guardado.getLong("depois_ate", 0));
                } else r.put("nova", JSONObject.NULL);
            } catch (IOException | JSONException e) {
                try { r.put("erro", true); } catch (JSONException x) { throw new IllegalStateException(x); }
            }
            js.accept("App.versao(" + r + ")");
        });
    }

    private static JSONObject le() throws IOException, JSONException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        copia(Fonte.AVISO, b, 65536);
        return new JSONObject(b.toString("UTF-8"));
    }

    /** Cala o aviso desta versao por um dia. Uma versao ainda mais nova avisa na hora. */
    void depois() {
        JSONObject v = nova;
        if (v != null) guardado.edit().putInt("depois_versao", v.optInt("versao")).putLong("depois_ate", agora() + UM_DIA).apply();
    }

    private static long agora() {
        return System.currentTimeMillis();
    }

    // ---------- baixar e instalar ----------

    void baixaEInstala() {
        if (nova == null || fio.isShutdown()) return;
        fio.execute(() -> {
            try {
                JSONObject v = le();          // pode ter saido outra ainda mais nova enquanto o aviso esperava
                String arquivo = v.getString("arquivo");
                if (!arquivo.startsWith(Fonte.ARQUIVOS) || arquivo.contains("..")) { parou("O endereço da versão nova não é o do projeto. Nada foi baixado"); return; }
                MessageDigest soma = MessageDigest.getInstance("SHA-256");
                long total = v.getLong("tamanho");
                int[] ultimo = {-1};
                try (OutputStream f = new FileOutputStream(apk())) {
                    copia(arquivo, new OutputStream() {
                        private long foi;
                        @Override public void write(int b) { throw new UnsupportedOperationException(); }
                        @Override public void write(byte[] b, int i, int n) throws IOException {
                            f.write(b, i, n);
                            soma.update(b, i, n);
                            foi += n;
                            int pct = (int) Math.min(99, foi * 100 / Math.max(1, total));
                            if (pct != ultimo[0]) { ultimo[0] = pct; js.accept("App.baixando(" + pct + ")"); }
                        }
                    }, LIMITE);
                }
                StringBuilder hex = new StringBuilder();
                for (byte b : soma.digest()) hex.append(String.format("%02x", b));
                PackageInfo p = tela.getPackageManager().getPackageArchiveInfo(apk().getPath(), 0);
                if (!hex.toString().equals(v.getString("sha256")) || p == null || !tela.getPackageName().equals(p.packageName)
                        || p.versionCode <= eu().versionCode) {
                    parou("O arquivo chegou com defeito e não foi instalado. Tente de novo");
                    return;
                }
                js.accept("App.baixando(100)");
                instala();
            } catch (IOException e) {
                parou("O download não terminou. Veja a conexão e tente de novo");
            } catch (Exception e) {
                parou("Não consegui atualizar. A versão atual continua funcionando");
            }
        });
    }

    @SuppressLint({"UnspecifiedImmutableFlag", "MissingPermission"})
    private void instala() throws IOException {
        PackageInstaller i = tela.getPackageManager().getPackageInstaller();
        sessao = -1;
        for (PackageInstaller.SessionInfo velha : i.getMySessions()) i.abandonSession(velha.getSessionId());
        PackageInstaller.SessionParams c = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        c.setAppPackageName(tela.getPackageName());
        c.setSize(apk().length());
        // a pessoa ja aceitou no app: quando o Android deixa, ele nao pergunta de novo
        if (Build.VERSION.SDK_INT >= 31) c.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
        int id = i.createSession(c);
        sessao = id;
        try (PackageInstaller.Session s = i.openSession(id)) {
            try (InputStream de = new FileInputStream(apk()); OutputStream para = s.openWrite("dreamstasy", 0, apk().length())) {
                byte[] b = new byte[65536];
                for (int n; (n = de.read(b)) > 0; ) para.write(b, 0, n);
                s.fsync(para);
            }
            int f = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
            s.commit(PendingIntent.getBroadcast(tela, id, new Intent(RESPOSTA).setPackage(tela.getPackageName()), f).getIntentSender());
        }
    }

    private void parou(String motivo) {
        js.accept("App.parou(" + JSONObject.quote(motivo) + ")");
    }

    private static void copia(String de, OutputStream para, int limite) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(de).openConnection();
        try {
            c.setConnectTimeout(5000);
            c.setReadTimeout(15000);
            c.setInstanceFollowRedirects(true);     // o GitHub entrega o arquivo por outro endereco dele; de https nunca passa para http
            c.setUseCaches(false);
            if (c.getResponseCode() != 200) throw new IOException("resposta " + c.getResponseCode());
            long esperado = c.getContentLengthLong(), foi = 0;
            try (InputStream i = c.getInputStream()) {
                byte[] b = new byte[16384];
                for (int n; (n = i.read(b)) > 0; ) {
                    if ((foi += n) > limite) throw new IOException("grande demais");
                    para.write(b, 0, n);
                }
            }
            if (esperado >= 0 && foi != esperado) throw new IOException("incompleto");
        } finally {
            c.disconnect();
        }
    }
}
