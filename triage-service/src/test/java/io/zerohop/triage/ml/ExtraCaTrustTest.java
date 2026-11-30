package io.zerohop.triage.ml;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.X509Certificate;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExtraCaTrustTest {
    /** Two certificates the JDK already ships, written as one PEM bundle (stand-ins for a platform CA bundle). */
    static List<X509Certificate> twoJdkRoots() throws Exception {
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        tmf.init((KeyStore) null);
        X509Certificate[] all = ((X509TrustManager) tmf.getTrustManagers()[0]).getAcceptedIssuers();
        return List.of(all[0], all[1]);
    }

    static String pem(List<X509Certificate> certs) throws Exception {
        StringBuilder b = new StringBuilder();
        for (X509Certificate c : certs) {
            b.append("-----BEGIN CERTIFICATE-----\n")
                    .append(Base64.getMimeEncoder(64, "\n".getBytes()).encodeToString(c.getEncoded()))
                    .append("\n-----END CERTIFICATE-----\n");
        }
        return b.toString();
    }

    @Test
    void readsEveryCertificateInTheBundleNamedByTheEnvironment(@TempDir Path dir) throws Exception {
        List<X509Certificate> certs = twoJdkRoots();
        Path bundle = Files.writeString(dir.resolve("ca.pem"), pem(certs));
        assertThat(ExtraCaTrust.parse(Files.newInputStream(bundle))).containsExactlyElementsOf(certs);
        assertThat(ExtraCaTrust.fromEnvironment(Map.of("NODE_EXTRA_CA_CERTS", bundle.toString())::get)).isPresent();
    }

    @Test
    void theTruststoreKeepsTheJdkDefaultsAndAddsTheExtras() throws Exception {
        List<X509Certificate> extra = twoJdkRoots();
        KeyStore store = ExtraCaTrust.store(extra);
        int jdk = ((X509TrustManager) defaultTrust()).getAcceptedIssuers().length;
        assertThat(store.size()).isEqualTo(jdk + extra.size());
        assertThat(store.getCertificateAlias(extra.get(0))).isNotNull();
    }

    @Test
    void noVariableOrAnUnreadableFileMeansTheJdkDefault(@TempDir Path dir) {
        assertThat(ExtraCaTrust.fromEnvironment(Map.<String, String>of()::get)).isEmpty();
        assertThat(ExtraCaTrust.fromEnvironment(Map.of("SSL_CERT_FILE", dir.resolve("missing.pem").toString())::get)).isEmpty();
    }

    static javax.net.ssl.TrustManager defaultTrust() throws Exception {
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        tmf.init((KeyStore) null);
        return tmf.getTrustManagers()[0];
    }
}
