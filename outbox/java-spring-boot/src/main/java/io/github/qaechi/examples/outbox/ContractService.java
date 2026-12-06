package io.github.qaechi.examples.outbox;

import io.github.qaechi.contracts.FieldSpec;
import io.github.qaechi.contracts.JobRequest;
import io.github.qaechi.outbox.spring.QaechiOutbox;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Saves a contract and requests its parse job in one transaction: both commit, or neither does.
 * A CDC relay later carries the committed request to the parser workers; nothing here talks to
 * Kafka or to the parser.
 */
@Service
public class ContractService {

    private final JdbcClient db;
    private final QaechiOutbox outbox;

    public ContractService(JdbcClient db, QaechiOutbox outbox) {
        this.db = db;
        this.outbox = outbox;
    }

    @Transactional
    public Contract upload(String contractNo, String title, String storagePath) {
        String id = "ct-" + UUID.randomUUID();
        // A duplicate contract number fails here, before any request is written.
        db.sql("INSERT INTO contracts (id, contract_no, title, storage_path, status) VALUES (?, ?, ?, ?, 'requested')")
                .params(id, contractNo, title, storagePath)
                .update();
        // One INSERT into qaechi_outbox on this transaction's connection.
        String jobId = outbox.request(JobRequest.builder(id, storagePath, "contract")
                .field("party", FieldSpec.TEXT)
                .field("amount", FieldSpec.NUMBER)
                .field("signed_on", FieldSpec.DATE)
                .build());
        db.sql("UPDATE contracts SET parse_job_id = ? WHERE id = ?").params(jobId, id).update();
        return find(id).orElseThrow();
    }

    public Optional<Contract> find(String id) {
        return db.sql("SELECT id, contract_no, title, storage_path, parse_job_id, status, result_id FROM contracts WHERE id = ?")
                .param(id)
                .query(Contract.class)
                .optional();
    }
}
