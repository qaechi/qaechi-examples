package io.github.qaechi.examples.outbox;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ContractController {

    public record UploadRequest(String contractNo, String title, String storagePath) {
    }

    private final ContractService contracts;

    public ContractController(ContractService contracts) {
        this.contracts = contracts;
    }

    /** Saves the contract and requests its parse job; answers at once with the job ID. */
    @PostMapping("/contracts")
    public ResponseEntity<Contract> upload(@RequestBody UploadRequest body) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(contracts.upload(body.contractNo(), body.title(), body.storagePath()));
    }

    @GetMapping("/contracts/{id}")
    public ResponseEntity<Contract> get(@PathVariable String id) {
        return ResponseEntity.of(contracts.find(id));
    }

    /** The contract number is taken: the transaction rolled back, so no parse job was requested. */
    @ExceptionHandler(DuplicateKeyException.class)
    public ResponseEntity<String> duplicate() {
        return ResponseEntity.status(HttpStatus.CONFLICT).body("contract number already exists");
    }
}
