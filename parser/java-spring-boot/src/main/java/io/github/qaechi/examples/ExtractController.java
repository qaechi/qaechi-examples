package io.github.qaechi.examples;

import io.github.qaechi.examples.qaechi.QaechiModels.Extraction;
import io.github.qaechi.examples.qaechi.QaechiModels.FieldSpec;
import io.github.qaechi.examples.qaechi.QaechiParserClient;
import java.util.List;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * Your own endpoint in front of qaechi-parser.
 * <pre>
 * curl -X POST localhost:8080/extract -H "Content-Type: application/json" \
 *      -d '{"source":"ledger.csv","docType":"ledger"}'
 * </pre>
 */
@RestController
public class ExtractController {

    public record ExtractRequest(String source, String docType, Boolean lines, List<FieldSpec> fields) {
    }

    private final QaechiParserClient qaechi;

    public ExtractController(QaechiParserClient qaechi) {
        this.qaechi = qaechi;
    }

    @PostMapping("/extract")
    public Extraction extract(@RequestBody ExtractRequest req) throws InterruptedException {
        boolean lines = req.lines() == null || req.lines();
        return qaechi.extract(req.source(), req.docType(), lines, req.fields() == null ? List.of() : req.fields());
    }
}
