#!/bin/sh
# Hosted demo on Vercel: internal service bindings use TLS with a platform CA. Node.js and Python pick it up from the
# standard CA environment variables; the JVM does not, so import any such bundle into a truststore before starting.
# Logs variable names and file paths only, never values.
set -e
STORE=/tmp/zerohop-truststore
cp "$JAVA_HOME/lib/security/cacerts" "$STORE"
chmod 600 "$STORE"
echo "vercel-entrypoint: CA-related variables present: $(env | cut -d= -f1 | grep -iE 'cert|_ca|ssl|tls' | tr '\n' ' ')" >&2
imported=0
for var in NODE_EXTRA_CA_CERTS SSL_CERT_FILE REQUESTS_CA_BUNDLE CURL_CA_BUNDLE VERCEL_CA_CERTS; do
  file=$(printenv "$var" || true)
  [ -n "$file" ] && [ -f "$file" ] || continue
  dir=$(mktemp -d)
  awk -v d="$dir" '/BEGIN CERTIFICATE/{n++} n{print > (d "/c" n ".pem")}' "$file"
  for c in "$dir"/c*.pem; do
    [ -f "$c" ] || continue
    if keytool -importcert -noprompt -keystore "$STORE" -storepass changeit -alias "$var-$(basename "$c" .pem)" -file "$c" >/dev/null 2>&1; then
      imported=$((imported + 1))
    fi
  done
  echo "vercel-entrypoint: imported certificates from \$$var ($file)" >&2
done
echo "vercel-entrypoint: $imported certificate(s) added to the JVM truststore" >&2
export JAVA_TOOL_OPTIONS="$JAVA_TOOL_OPTIONS -Djavax.net.ssl.trustStore=$STORE -Djavax.net.ssl.trustStorePassword=changeit"
exec java -jar /app/app.jar "$@"
