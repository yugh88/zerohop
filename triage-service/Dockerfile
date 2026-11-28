# Build context: repository root (needs ../contracts for taxonomy.json and demo-seed.json).
#   docker build -f triage-service/Dockerfile -t zerohop/triage-service .
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY contracts ./contracts
COPY triage-service/.mvn ./triage-service/.mvn
COPY triage-service/mvnw triage-service/pom.xml ./triage-service/
WORKDIR /src/triage-service
RUN ./mvnw -q -B dependency:go-offline
COPY triage-service/src ./src
RUN ./mvnw -q -B -DskipTests package && cp target/triage-service-*.jar /app.jar

FROM eclipse-temurin:21-jre
RUN groupadd -g 10001 app && useradd -u 10001 -g app -M -s /usr/sbin/nologin app
WORKDIR /app
COPY --from=build /app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75 -XX:+ExitOnOutOfMemoryError -Djava.io.tmpdir=/tmp"
# No curl in the JRE image: bash /dev/tcp is enough for a readiness probe.
HEALTHCHECK --interval=15s --timeout=3s --start-period=60s --retries=5 \
  CMD bash -c 'exec 3<>/dev/tcp/127.0.0.1/8080 && printf "GET /actuator/health/readiness HTTP/1.0\r\n\r\n" >&3 && grep -q "UP" <&3'
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
