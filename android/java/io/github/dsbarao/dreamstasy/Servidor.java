package io.github.dsbarao.dreamstasy;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.Proxy;
import java.net.URL;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.json.JSONObject;

/** Descobre em qual endereco o servidor responde: em casa ou fora dela. */
final class Servidor {
    /** Versao da conversa com o servidor que este app entende; a mesma de nucleo/inicio.py. */
    static final int API = 1;
    /** Para quem ainda nao digitou nada: o nome que o servidor costuma ter na rede de casa. */
    static final String PADRAO = "dreamstasy";
    static final int NAO = 0, SIM = 1, NOVO = 2;       // NOVO: respondeu, mas fala uma versao que este app nao conhece
    private static final int ESPERA_MS = 4000, FOLGA_MS = 600;
    private static final ExecutorService FIOS = Executors.newCachedThreadPool();

    private Servidor() {}

    /** Endereco digitado pela pessoa: nome ou IP, com porta opcional. Devolve null se nao servir. */
    static String limpa(String texto) {
        String s = texto.trim().toLowerCase(java.util.Locale.ROOT).replaceFirst("^http://", "").replaceFirst("/+$", "");
        if (!s.matches("[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?(:\\d{1,5})?")) return null;
        int dois = s.indexOf(':');
        if (dois > 0) {
            int porta = Integer.parseInt(s.substring(dois + 1));
            if (porta < 1 || porta > 65535) return null;
        }
        return s;
    }

    /** Sem porta, vale a do Dreamstasy e depois a comum dos sites. O navegador nao mostra a porta 80. */
    static String[] portas(String e) {
        if (e.isEmpty()) return new String[0];
        if (e.endsWith(":80")) return new String[] {e.substring(0, e.length() - 3)};
        return e.indexOf(':') > 0 ? new String[] {e} : new String[] {e + ":7777", e};
    }

    /** Tenta todos ao mesmo tempo. Assim que um responde, os que vem antes dele na ordem tem so mais um instante. */
    static String procura(Iterable<String> ordem, boolean[] novo) {
        Map<String, Future<Integer>> tentativas = new LinkedHashMap<>();
        for (String e : ordem) if (e != null && !e.isEmpty() && !tentativas.containsKey(e)) tentativas.put(e, FIOS.submit(() -> responde(e)));
        long limite = agora() + ESPERA_MS + 1500;
        boolean achou = false;
        try {
            while (true) {
                boolean falta = false;
                String melhor = null;
                for (Map.Entry<String, Future<Integer>> t : tentativas.entrySet()) {
                    if (!t.getValue().isDone()) { falta = true; continue; }
                    int r = t.getValue().get();
                    if (r == NOVO) novo[0] = true;
                    if (r == SIM) { melhor = t.getKey(); break; }
                }
                if (melhor != null && !achou) { achou = true; limite = Math.min(limite, agora() + FOLGA_MS); }
                if (!falta || agora() >= limite) return melhor;
                Thread.sleep(40);
            }
        } catch (ExecutionException e) {
            throw new IllegalStateException(e);        // responde() nao lanca nada
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return null;
        } finally {
            for (Future<Integer> f : tentativas.values()) f.cancel(true);
        }
    }

    private static long agora() {
        return TimeUnit.NANOSECONDS.toMillis(System.nanoTime());
    }

    /** So vale se for mesmo o Dreamstasy: em outra rede, o mesmo IP pode ser de outro aparelho. */
    private static int responde(String endereco) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL("http://" + endereco + "/saude").openConnection(Proxy.NO_PROXY);
            c.setConnectTimeout(ESPERA_MS);
            c.setReadTimeout(ESPERA_MS + 1000);
            c.setInstanceFollowRedirects(false);
            c.setUseCaches(false);
            if (c.getResponseCode() != 200) return NAO;
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            try (InputStream i = c.getInputStream()) {
                byte[] p = new byte[4096];
                for (int n; b.size() < 20000 && (n = i.read(p)) > 0; ) b.write(p, 0, n);
            }
            JSONObject d = new JSONObject(b.toString("UTF-8"));
            if (d.has("api")) return d.getInt("api") <= API ? SIM : NOVO;
            String nome = c.getHeaderField("Server");              // ate a 0.10 so havia o nome; a conversa e a mesma
            return nome != null && nome.startsWith("Dreamstasy") ? SIM : NAO;
        } catch (Exception e) {
            return NAO;
        } finally {
            if (c != null) c.disconnect();
        }
    }
}
