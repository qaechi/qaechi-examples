package io.github.qaechi.examples.outbox;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.github.qaechi.contracts.ResultEvent;
import java.time.OffsetDateTime;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatusCode;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.client.RestClient;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** The upload writes the contract and its parse request together, or neither. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
class ContractUploadTest {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer POSTGRES = new PostgreSQLContainer("postgres:18-alpine");

    @LocalServerPort
    int port;

    @Autowired
    JdbcClient db;

    @Autowired
    ContractService contracts;

    @Autowired
    ParseResults results;

    @Autowired
    TransactionTemplate tx;

    RestClient http;

    @BeforeEach
    void setUp() {
        db.sql("DELETE FROM qaechi_outbox").update();
        db.sql("DELETE FROM contracts").update();
        http = RestClient.builder().baseUrl("http://127.0.0.1:" + port)
                .defaultStatusHandler(HttpStatusCode::isError, (req, res) -> { })
                .build();
    }

    @Test
    void uploadWritesTheContractAndOneParseRequest() {
        Contract c = http.post().uri("/contracts")
                .body(Map.of("contractNo", "C-2026-001", "title", "Supply agreement", "storagePath", "contracts/c-2026-001.pdf"))
                .retrieve().body(Contract.class);

        assertThat(c.status()).isEqualTo("requested");
        assertThat(c.parseJobId()).startsWith("qo-contracts-");

        Map<String, Object> row = db.sql("SELECT aggregatetype, aggregateid, type, payload::text AS payload FROM qaechi_outbox")
                .query().singleRow();
        assertThat(row).containsEntry("aggregatetype", "qaechi.parse.jobs").containsEntry("aggregateid", c.id());
        JsonNode payload = JsonMapper.shared().readTree((String) row.get("payload"));
        assertThat(payload.path("jobId").asString()).isEqualTo(c.parseJobId());
        assertThat(payload.path("request").path("documentId").asString()).isEqualTo(c.id());
        assertThat(payload.path("request").path("source").asString()).isEqualTo("contracts/c-2026-001.pdf");
        assertThat(payload.path("request").path("docType").asString()).isEqualTo("contract");
        assertThat(payload.path("request").path("fields")).hasSize(3);
    }

    @Test
    void aDuplicateContractNumberWritesNoRequest() {
        Map<String, String> body = Map.of("contractNo", "C-2026-002", "title", "Lease", "storagePath", "contracts/lease.pdf");
        assertThat(http.post().uri("/contracts").body(body).retrieve().toBodilessEntity().getStatusCode().value()).isEqualTo(201);
        assertThat(http.post().uri("/contracts").body(body).retrieve().toBodilessEntity().getStatusCode().value()).isEqualTo(409);

        assertThat(count("contracts")).isEqualTo(1);
        assertThat(count("qaechi_outbox")).isEqualTo(1);
    }

    @Test
    void aRollbackAfterTheRequestTakesTheRequestWithIt() {
        assertThatThrownBy(() -> tx.executeWithoutResult(s -> {
            contracts.upload("C-2026-003", "Service agreement", "contracts/service.pdf");
            throw new IllegalStateException("a later step of the same transaction failed");
        })).isInstanceOf(IllegalStateException.class);

        assertThat(count("contracts")).isZero();
        assertThat(count("qaechi_outbox")).isZero();
    }

    @Test
    void aResultEventMarksTheContractOnceEvenWhenRepeated() {
        Contract c = contracts.upload("C-2026-004", "NDA", "contracts/nda.pdf");
        ResultEvent done = new ResultEvent(null, c.parseJobId(), c.id(), "contract", ResultEvent.SUCCEEDED,
                "res-1", null, null, null, null, null, 1, OffsetDateTime.now());

        results.onResult(done);
        results.onResult(new ResultEvent(null, c.parseJobId(), c.id(), "contract", ResultEvent.FAILED,
                null, null, null, "late duplicate", "internal", null, 2, OffsetDateTime.now()));

        Contract after = contracts.find(c.id()).orElseThrow();
        assertThat(after.status()).isEqualTo("parsed");
        assertThat(after.resultId()).isEqualTo("res-1");
    }

    private long count(String table) {
        return db.sql("SELECT count(*) FROM " + table).query(Long.class).single();
    }
}
