package io.github.qaechi.examples.outbox;

import io.github.qaechi.contracts.ResultEvent;
import io.github.qaechi.outbox.spring.QaechiResultListener;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Component;

/**
 * Marks a contract parsed when its result event arrives on {@code qaechi.parse.results}. Events
 * come at least once, so the update is by job ID and a repeat changes nothing. Off by default
 * ({@code example.results.enabled}): it needs the relay, Kafka and the parser workers of an
 * Enterprise setup. Only events for this application's job IDs ({@code qaechi.outbox.job-id-prefix})
 * reach it.
 */
@Component
public class ParseResults {

    private final JdbcClient db;

    public ParseResults(JdbcClient db) {
        this.db = db;
    }

    @QaechiResultListener(groupId = "contracts-example", autoStartup = "${example.results.enabled:false}")
    public void onResult(ResultEvent event) {
        db.sql("UPDATE contracts SET status = ?, result_id = ? WHERE parse_job_id = ? AND status = 'requested'")
                .params(event.succeeded() ? "parsed" : "parse_failed", event.resultId(), event.jobId())
                .update();
    }
}
