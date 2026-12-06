# Java: request parse jobs in your own transaction (Spring Boot)

A contract upload API. Saving a contract and requesting its parse job are **one transaction**:
both commit, or neither does. A request is never lost between your database and the parser, and
a rolled-back upload leaves no request behind.

Requires Java 21+ and Maven 3.9+, and Docker for the tests. Spring Boot 4.2,
`io.github.qaechi` 1.0.2 from [Maven Central](https://central.sonatype.com/namespace/io.github.qaechi).

```text
POST /contracts ──▶ @Transactional upload
                      ├─ INSERT contracts
                      └─ INSERT qaechi_outbox (the parse request)   ── one commit
                                     │
                                     ▼  CDC relay (Enterprise)
                             qaechi.parse.jobs ─▶ parser workers ─▶ qaechi.parse.results
                                                                          │
                     ParseResults.onResult ◀── @QaechiResultListener ◀───┘  marks the contract parsed
```

This sample covers your side: the tables and the transaction. Carrying the requests to Kafka and
running the workers is part of an [Enterprise setup](https://qaechi.github.io/enterprise/); there
the same code receives the results.

## 1. Declare the dependency

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.github.qaechi</groupId>
      <artifactId>qaechi-bom</artifactId>
      <version>1.0.2</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.github.qaechi</groupId>
    <artifactId>qaechi-outbox-spring-boot-starter</artifactId>
  </dependency>
  <!-- Only for the result listener -->
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-kafka</artifactId>
  </dependency>
</dependencies>
```

Gradle:

```kotlin
implementation(platform("io.github.qaechi:qaechi-bom:1.0.2"))
implementation("io.github.qaechi:qaechi-outbox-spring-boot-starter")
implementation("org.springframework.boot:spring-boot-starter-kafka")
```

## 2. Add the outbox table to your migrations

[`V2__qaechi_outbox.sql`](src/main/resources/db/migration/V2__qaechi_outbox.sql) is a copy of
`db/qaechi-outbox/postgresql.sql` from the `qaechi-outbox` jar (`mysql.sql` for MySQL). Put it next
to your own tables in Flyway or Liquibase.

## 3. Request the parse job where you save your row

```java
@Transactional
public Contract upload(String contractNo, String title, String storagePath) {
    String id = "ct-" + UUID.randomUUID();
    db.sql("INSERT INTO contracts (id, contract_no, title, storage_path, status) VALUES (?, ?, ?, ?, 'requested')")
            .params(id, contractNo, title, storagePath)
            .update();
    String jobId = outbox.request(JobRequest.builder(id, storagePath, "contract")
            .field("party", FieldSpec.TEXT)
            .field("amount", FieldSpec.NUMBER)
            .field("signed_on", FieldSpec.DATE)
            .build());
    db.sql("UPDATE contracts SET parse_job_id = ? WHERE id = ?").params(jobId, id).update();
    return find(id).orElseThrow();
}
```

- `outbox.request` is one INSERT on the transaction's connection, so JPA, jOOQ, MyBatis and
  `JdbcClient` all work. Outside a transaction it throws.
- The job ID is made before the commit: keep it with your row.
- Give each service its own prefix (`qaechi.outbox.job-id-prefix: qo-contracts-`).

## 4. Receive the result

[`ParseResults`](src/main/java/io/github/qaechi/examples/outbox/ParseResults.java) updates the
contract by job ID when its result event arrives, so a repeated event changes nothing. It is off
here (`example.results.enabled=false`) and is turned on where the relay and Kafka run.

A new listener group starts at the oldest result (the starter's default since 1.0.2), so a result
published before the listener first joined (a first deploy, a fast first job) is not skipped.
Replaying old results is safe for the same reason as above. Your own
`spring.kafka.consumer.auto-offset-reset` takes precedence.

## Run it

```bash
docker compose -f ../docker-compose.yml up -d --wait   # a PostgreSQL that stands for yours
mvn spring-boot:run
curl -X POST http://127.0.0.1:8080/contracts -H 'Content-Type: application/json' \
  -d '{"contractNo":"C-2026-001","title":"Supply agreement","storagePath":"contracts/c-2026-001.pdf"}'
# {"id":"ct-...","parseJobId":"qo-contracts-...","status":"requested",...}
```

The same contract number again answers 409, and no second request is written.

## Test

```bash
mvn verify
```

[`ContractUploadTest`](src/test/java/io/github/qaechi/examples/outbox/ContractUploadTest.java) runs
PostgreSQL in Testcontainers and checks:

- an upload writes the contract and one outbox row whose payload is the job message (job ID,
  document, fields);
- a duplicate contract number writes no request;
- a rollback after the request takes the request with it;
- a result event marks the contract once, and a late repeat changes nothing.
