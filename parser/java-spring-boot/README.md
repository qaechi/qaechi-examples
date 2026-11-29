# Java: a Spring Boot app that calls qaechi-parser

qaechi-parser is a Python engine, so a Java app uses it as a **service**: run the qaechi-parser
container next to your app and call its HTTP API with Spring's `RestClient`.

Requires Java 21+ and Maven 3.9+ (or open the folder in IntelliJ IDEA / VS Code).
Spring Boot 4.2.

## 1. Declare the dependency

Your app depends on the **service**. Run it with the compose snippet from the
[Node.js sample](../node-express/README.md#1-declare-the-dependency), or the repository's
`compose/docker-compose.yml`.

In Maven you only need Spring Web MVC (it brings `RestClient` and Jackson):

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-webmvc</artifactId>
</dependency>
```

Gradle:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-webmvc")
```

Copy the `qaechi` package (`QaechiParserClient`, `QaechiModels`, `QaechiParserProperties`) into your
project. An official Java client is planned under the `io.github.qaechi` group.

## 2. Configure and use it

```yaml
# application.yml
qaechi:
  parser:
    base-url: ${QAECHI_PARSER_URL:http://127.0.0.1:3100}
    token: ${QAECHI_INTERNAL_TOKEN:}
    job-timeout: 10m
```

```java
@Service
class InvoiceService {
    private final QaechiParserClient qaechi;
    InvoiceService(QaechiParserClient qaechi) { this.qaechi = qaechi; }

    long total(String file) throws InterruptedException {
        Extraction result = qaechi.extract(file, "ledger", true, List.of());
        // Every value carries its evidence: result.total().provenance().quote()
        return ((Number) result.total().value()).longValue();
    }
}
```

Ask for your own fields (LLM route; the service needs a model):

```java
qaechi.extract("contract.pdf", "contract", false,
        List.of(new FieldSpec("fee", "integer", "monthly fee")));
```

A `null` value means the service found no evidence. Treat it as "needs review", not as zero.

## 3. Run this sample

Start the service first (see the main README), then:

```bash
export QAECHI_INTERNAL_TOKEN=dev-local-token      # Windows PowerShell: $env:QAECHI_INTERNAL_TOKEN="dev-local-token"
mvn spring-boot:run
curl -X POST localhost:8080/extract -H "Content-Type: application/json" \
     -d '{"source":"ledger.csv","docType":"ledger"}'
mvn test                                        # integration test, needs the service
```
