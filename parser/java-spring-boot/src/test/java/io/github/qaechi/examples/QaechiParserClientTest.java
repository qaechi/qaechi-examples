package io.github.qaechi.examples;

import static org.assertj.core.api.Assertions.assertThat;

import io.github.qaechi.examples.qaechi.QaechiModels.Extraction;
import io.github.qaechi.examples.qaechi.QaechiModels.LineItem;
import io.github.qaechi.examples.qaechi.QaechiParserClient;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

/**
 * Integration test against a running qaechi-parser service. Values match shared/expected/ledger.json.
 * Runs when QAECHI_INTERNAL_TOKEN is set (CI sets it after starting the service).
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@EnabledIfEnvironmentVariable(named = "QAECHI_INTERNAL_TOKEN", matches = ".+")
class QaechiParserClientTest {

    @Autowired
    QaechiParserClient qaechi;

    @Test
    void returnsLedgerWithEvidence() throws Exception {
        Extraction result = qaechi.extract("ledger.csv", "ledger", true, List.of());

        assertThat(result.route()).isEqualTo("parser");
        assertThat(result.lines()).extracting(LineItem::label)
                .containsExactly("Design work", "Hosting", "Refund");
        assertThat(result.lines()).extracting(l -> l.amount().provenance().quote())
                .containsExactly("Design work | 1 | 1,200,000", "Hosting | 12 | 30000", "Refund | 1 | (5000)");
        assertThat(((Number) result.total().value()).longValue()).isEqualTo(1_225_000L);
    }
}
