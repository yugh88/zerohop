package io.zerohop.triage.ml;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Function;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Trust for platform-internal TLS. Some hosts (Vercel service bindings, corporate proxies) give internal endpoints
 * certificates from a private CA and announce the bundle through the variables Node.js and Python read
 * ({@code NODE_EXTRA_CA_CERTS}, {@code SSL_CERT_FILE}, …). The JVM ignores those, so this builds an SSLContext that
 * trusts the JDK defaults plus every certificate in the announced PEM files. Parsing is in-process (milliseconds).
 */
final class ExtraCaTrust {
    private static final Logger log = LoggerFactory.getLogger(ExtraCaTrust.class);
    static final List<String> VARIABLES = List.of("NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE");

    private ExtraCaTrust() {
    }

    /** The SSLContext to use, or empty when no variable names a readable bundle (then the JDK default applies). */
    static Optional<SSLContext> fromEnvironment(Function<String, String> env) {
        List<X509Certificate> extra = new ArrayList<>();
        List<String> used = new ArrayList<>();
        for (String name : VARIABLES) {
            String file = env.apply(name);
            if (file == null || file.isBlank() || !Files.isReadable(Path.of(file))) {
                continue;
            }
            try (InputStream in = Files.newInputStream(Path.of(file))) {
                List<X509Certificate> certs = parse(in);
                extra.addAll(certs);
                used.add(name + " (" + certs.size() + ")");
            } catch (IOException | GeneralSecurityException e) {
                log.warn("Could not read the CA bundle named by {}: {}", name, e.getMessage());
            }
        }
        if (extra.isEmpty()) {
            return Optional.empty();
        }
        try {
            SSLContext ctx = context(extra);
            log.info("Trusting {} extra CA certificate(s) from {}", extra.size(), String.join(", ", used));
            return Optional.of(ctx);
        } catch (GeneralSecurityException | IOException e) {
            log.warn("Could not build a truststore from the extra CA bundle: {}", e.getMessage());
            return Optional.empty();
        }
    }

    static Optional<SSLContext> fromEnvironment() {
        Map<String, String> env = System.getenv();
        return fromEnvironment(env::get);
    }

    static List<X509Certificate> parse(InputStream pem) throws GeneralSecurityException {
        Collection<? extends Certificate> certs = CertificateFactory.getInstance("X.509").generateCertificates(pem);
        return certs.stream().filter(X509Certificate.class::isInstance).map(X509Certificate.class::cast).toList();
    }

    /** JDK default trust anchors plus {@code extra}. */
    static SSLContext context(List<X509Certificate> extra) throws GeneralSecurityException, IOException {
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(store(extra));
        SSLContext ctx = SSLContext.getInstance("TLS");
        ctx.init(null, tmf.getTrustManagers(), null);
        return ctx;
    }

    static KeyStore store(List<X509Certificate> extra) throws GeneralSecurityException, IOException {
        KeyStore store = KeyStore.getInstance(KeyStore.getDefaultType());
        store.load(null, null);
        TrustManagerFactory defaults = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        defaults.init((KeyStore) null);
        int i = 0;
        for (var tm : defaults.getTrustManagers()) {
            if (tm instanceof javax.net.ssl.X509TrustManager x) {
                for (X509Certificate c : x.getAcceptedIssuers()) {
                    store.setCertificateEntry("jdk-" + i++, c);
                }
            }
        }
        for (X509Certificate c : extra) {
            store.setCertificateEntry("extra-" + i++, c);
        }
        return store;
    }
}
