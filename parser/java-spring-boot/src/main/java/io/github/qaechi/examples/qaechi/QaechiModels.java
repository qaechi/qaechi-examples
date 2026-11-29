package io.github.qaechi.examples.qaechi;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;
import java.util.List;
import java.util.Map;

/**
 * Request and response types of the qaechi-parser HTTP API (camelCase JSON).
 * They mirror qaechi/parser/schemas.py. Unknown fields are ignored so newer services stay compatible.
 */
public final class QaechiModels {

    private QaechiModels() {
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record FieldSpec(String name, String kind, String description) {
    }

    /** {@code source} is a path relative to the service's QAECHI_SOURCE_DIR, or a key in its object store. */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record JobRequest(String documentId, String source, String docType,
                             List<FieldSpec> fields, Boolean lines) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Job(String jobId, String status, String documentId, String docType,
                      String error, String resultId) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Provenance(String documentId, Integer chunkId, Integer page, String quote) {
    }

    /** {@code value} is a String, a Number or null. A null value means "no evidence", never a guess. */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record FieldValue(Object value, double confidence, Provenance provenance) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record LineItem(String label, FieldValue amount) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record QuoteCheck(int checked, List<String> notInSource) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Extraction(String id, String jobId, String documentId, String docType,
                             String route, String parser, String parserVersion,
                             Map<String, FieldValue> fields, List<LineItem> lines, FieldValue total,
                             String groundedness, QuoteCheck quoteCheck, boolean stub,
                             List<String> notes, String createdAt) {
    }
}
