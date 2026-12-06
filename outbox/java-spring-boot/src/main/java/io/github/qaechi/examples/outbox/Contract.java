package io.github.qaechi.examples.outbox;

/**
 * A row of the contracts table. {@code parseJobId} links it to its parse job; {@code status} is
 * {@code requested} until the result event arrives, then {@code parsed} or {@code parse_failed}.
 */
public record Contract(String id, String contractNo, String title, String storagePath, String parseJobId,
                       String status, String resultId) {
}
