package io.github.dsbarao.dreamstasy;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.IBinder;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Tela unica do app. A pagina vem de dentro do APK, mas e entregue como se fosse http://ENDERECO/ :
 * assim ela conversa direto com o servidor, que so aceita pedidos vindos do proprio endereco, e abre mesmo com ele fora do ar.
 */
@SuppressWarnings("deprecation")
public final class Principal extends Activity {
    private static final String JELLYFIN = "org.jellyfin.mobile", TAILSCALE = "com.tailscale.ipn";
    private static final int PORTA_JELLYFIN = 8096;
    private static final String REGRAS = "default-src 'none'; script-src 'self'; style-src 'self'; img-src data: %1$s; connect-src 'self' %1$s; "
            + "base-uri 'none'; form-action 'none'; frame-ancestors 'none'";

    private final ExecutorService fio = Executors.newSingleThreadExecutor();
    private WebView tela;
    private SharedPreferences guardado;
    private ConnectivityManager redes;
    private Atualizacao atualizacao;
    private ConnectivityManager.NetworkCallback ouvinte;
    private volatile String atual;                  // endereco em que a pagina esta aberta agora
    private volatile int margemAlta, margemBaixa;   // em pixels da pagina

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        guardado = getSharedPreferences("dreamstasy", MODE_PRIVATE);
        redes = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);

        atualizacao = new Atualizacao(this, this::js);

        tela = new WebView(this);
        tela.setBackgroundColor(getColor(R.color.fundo));
        tela.setOverScrollMode(View.OVER_SCROLL_NEVER);
        setContentView(tela, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        else ajustaBarras(false);
        if (Build.VERSION.SDK_INT >= 29) getWindow().setNavigationBarContrastEnforced(false);
        tela.setOnApplyWindowInsetsListener((v, m) -> { margens(m); return m; });

        WebSettings s = tela.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setGeolocationEnabled(false);
        tela.addJavascriptInterface(new Ponte(), "Aparelho");
        tela.setWebViewClient(new Cliente());

        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0, this::volta);

        String ultimo = guardado.getString("ultimo", "");
        abre(ultimo.isEmpty() ? Servidor.PADRAO : ultimo);
    }

    private void abre(String endereco) {
        atual = endereco;
        tela.loadUrl("http://" + endereco + "/");
    }

    void js(String comando) {
        runOnUiThread(() -> { if (tela != null) tela.evaluateJavascript("typeof App==='object'&&" + comando, null); });
    }

    // ---------- barras do sistema ----------

    private void margens(WindowInsets m) {
        float d = getResources().getDisplayMetrics().density;
        int alto = m.getSystemWindowInsetTop(), baixo = m.getSystemWindowInsetBottom();
        // com o teclado aberto, a tela encolhe em vez de a pagina ganhar margem
        boolean teclado = Build.VERSION.SDK_INT >= 30 && m.isVisible(WindowInsets.Type.ime());
        ViewGroup.MarginLayoutParams p = (ViewGroup.MarginLayoutParams) tela.getLayoutParams();
        int fundo = teclado ? baixo : 0;
        int esquerda = m.getSystemWindowInsetLeft(), direita = m.getSystemWindowInsetRight();   // barra ao lado, com o celular deitado
        if (p.bottomMargin != fundo || p.leftMargin != esquerda || p.rightMargin != direita) {
            p.setMargins(esquerda, 0, direita, fundo);
            tela.setLayoutParams(p);
        }
        margemAlta = Math.round(alto / d);
        margemBaixa = teclado ? 0 : Math.round(baixo / d);
        js("App.margens(" + margemAlta + "," + margemBaixa + ")");
    }

    /** Icones escuros sobre tema claro, e claros sobre tema escuro. */
    private void ajustaBarras(boolean claro) {
        int f = View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION;
        if (claro) f |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
        getWindow().getDecorView().setSystemUiVisibility(f);
    }

    // ---------- botao voltar ----------

    /** Fecha os ajustes, se estiverem abertos; senao, sai do app sem encerrar. */
    private void volta() {
        tela.evaluateJavascript("typeof App==='object'&&App.voltar()", r -> { if (!"true".equals(r)) moveTaskToBack(true); });
    }

    @Override
    public void onBackPressed() {
        volta();
    }

    // ---------- vida da tela ----------

    @Override
    protected void onStart() {
        super.onStart();
        tela.onResume();
        ouvinte = new ConnectivityManager.NetworkCallback() {
            private boolean primeira = true;
            @Override public void onAvailable(Network n) { if (!primeira) js("App.rede()"); primeira = false; }
            @Override public void onLost(Network n) { primeira = false; js("App.rede()"); }
        };
        redes.registerDefaultNetworkCallback(ouvinte);
    }

    @Override
    protected void onResume() {
        super.onResume();
        atualizacao.voltou();
    }

    @Override
    protected void onStop() {
        redes.unregisterNetworkCallback(ouvinte);
        CookieManager.getInstance().flush();      // guarda ja a entrada; o Android pode encerrar o app a qualquer momento
        tela.onPause();            // para as consultas e a animacao em segundo plano
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        fio.shutdownNow();
        atualizacao.encerra();
        ((ViewGroup) tela.getParent()).removeView(tela);
        tela.destroy();
        tela = null;
        super.onDestroy();
    }

    // ---------- procurar o servidor ----------

    private void procura() {
        List<String> ordem = new ArrayList<>();
        String casa = guardado.getString("casa", ""), fora = guardado.getString("fora", "");
        for (String e : Servidor.portas(casa)) ordem.add(e);
        for (String e : Servidor.portas(fora)) ordem.add(e);
        if (casa.isEmpty() && fora.isEmpty()) for (String e : Servidor.portas(Servidor.PADRAO)) ordem.add(e);
        boolean[] novo = {false};
        String achado = Servidor.procura(ordem, novo);
        if (achado != null) guardado.edit().putString("ultimo", achado).apply();
        if (achado != null && !achado.equals(atual)) {
            runOnUiThread(() -> { if (tela != null) abre(achado); });
            return;
        }
        NetworkCapabilities c = redes.getNetworkCapabilities(redes.getActiveNetwork());
        String rede = c == null ? "nenhuma" : c.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                || c.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) ? "wifi" : "celular";
        try {
            js("App.resultado(" + new JSONObject().put("achou", achado != null).put("novo", achado == null && novo[0]).put("rede", rede)
                    .put("vpn", c != null && c.hasTransport(NetworkCapabilities.TRANSPORT_VPN))
                    .put("tailscale", getPackageManager().getLaunchIntentForPackage(TAILSCALE) != null) + ")");
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    // ---------- abrir os programas ----------

    /** Jellyfin abre no aplicativo dele, se existir; o resto abre numa aba do navegador, que volta para ca. */
    private void abreFora(Uri u) {
        if (!"http".equals(u.getScheme()) && !"https".equals(u.getScheme())) return;
        if (u.getPort() == PORTA_JELLYFIN && u.getFragment() == null) {     // o app dele nao aceita abrir num titulo; o navegador, sim
            Intent app = getPackageManager().getLaunchIntentForPackage(JELLYFIN);
            if (app != null) { startActivity(app); return; }
        }
        Intent i = new Intent(Intent.ACTION_VIEW, u);
        Bundle aba = new Bundle();
        aba.putBinder("android.support.customtabs.extra.SESSION", (IBinder) null);
        i.putExtras(aba);
        try {
            startActivity(i);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, R.string.sem_navegador, Toast.LENGTH_LONG).show();
        }
    }

    /** O que a pagina pode pedir ao Android. So a pagina do proprio app e carregada, entao so ela enxerga isto. */
    private final class Ponte {
        @JavascriptInterface public String tema() { return guardado.getString("tema", ""); }
        @JavascriptInterface public void guardaTema(String t) { guardado.edit().putString("tema", t).apply(); }
        @JavascriptInterface public String conta() { return guardado.getString("jellyfin", ""); }
        @JavascriptInterface public void guardaConta(String c) { guardado.edit().putString("jellyfin", c).apply(); }
        @JavascriptInterface public void barraClara(boolean claro) { runOnUiThread(() -> ajustaBarras(claro)); }
        @JavascriptInterface public int margemAlta() { return margemAlta; }
        @JavascriptInterface public int margemBaixa() { return margemBaixa; }
        @JavascriptInterface public String endereco(String qual) { return guardado.getString("fora".equals(qual) ? "fora" : "casa", ""); }

        /** Devolve a mensagem de erro, ou vazio se guardou. Os dois vazios voltam ao nome padrao. */
        @JavascriptInterface public String guardaEnderecos(String casa, String fora) {
            String c = casa.trim().isEmpty() ? "" : Servidor.limpa(casa), f = fora.trim().isEmpty() ? "" : Servidor.limpa(fora);
            if (c == null || f == null) return "Use só o nome ou o número do servidor, como dreamstasy ou dreamstasy:7777";
            guardado.edit().putString("casa", c).putString("fora", f).apply();
            return "";
        }

        @JavascriptInterface public void procura() { if (!fio.isShutdown()) fio.execute(Principal.this::procura); }

        @JavascriptInterface public String versao() { return atualizacao.nomeAtual(); }
        @JavascriptInterface public void procuraVersao() { atualizacao.procura(); }
        @JavascriptInterface public void atualiza() { atualizacao.baixaEInstala(); }
        @JavascriptInterface public void depois() { atualizacao.depois(); }

        @JavascriptInterface public void abreTailscale() {
            Intent i = getPackageManager().getLaunchIntentForPackage(TAILSCALE);
            if (i != null) runOnUiThread(() -> startActivity(i));
        }
    }

    private final class Cliente extends WebViewClient {
        private final Map<String, String> tipos = new HashMap<>();

        Cliente() {
            tipos.put("html", "text/html");
            tipos.put("css", "text/css");
            tipos.put("js", "text/javascript");
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            String caminho = u.getPath();
            if ("http".equals(u.getScheme()) && jellyfin().equals(u.getAuthority())) return null;     // as capas e a biblioteca vem direto dele
            if (!"http".equals(u.getScheme()) || !atual.equals(u.getAuthority())) return resposta(403, "Recusado", "text/plain", null);
            if (!"GET".equals(r.getMethod())) return null;
            String nome = "/".equals(caminho) ? "index.html" : caminho != null && caminho.matches("/app/[a-z]+\\.(css|js)") ? caminho.substring(1) : null;
            if (nome == null) return "/favicon.ico".equals(caminho) ? resposta(404, "Nao tem", "text/plain", null) : null;   // null: vai ao servidor
            try {
                return resposta(200, "OK", tipos.get(nome.substring(nome.lastIndexOf('.') + 1)), getAssets().open("pagina/" + nome));
            } catch (IOException e) {
                return resposta(404, "Nao tem", "text/plain", null);
            }
        }

        /** O Jellyfin fica no mesmo endereco do servidor, na porta dele. */
        private String jellyfin() { return atual.replaceFirst(":\\d+$", "") + ":" + PORTA_JELLYFIN; }

        private WebResourceResponse resposta(int codigo, String motivo, String tipo, java.io.InputStream corpo) {
            Map<String, String> c = new HashMap<>();
            c.put("Content-Security-Policy", String.format(REGRAS, "http://" + jellyfin()));
            c.put("Cache-Control", "no-store");
            c.put("X-Content-Type-Options", "nosniff");
            return new WebResourceResponse(tipo, "utf-8", codigo, motivo, c, corpo == null ? new ByteArrayInputStream(new byte[0]) : corpo);
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            abreFora(r.getUrl());
            return true;
        }

        @Override
        public boolean onRenderProcessGone(WebView v, android.webkit.RenderProcessGoneDetail d) {
            recreate();
            return true;
        }
    }
}
