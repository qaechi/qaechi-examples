package io.github.qaechi.examples.qaechi;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Where the qaechi-parser service is and how long to wait for it.
 * Set in application.yml or with QAECHI_PARSER_URL / QAECHI_INTERNAL_TOKEN.
 */
@ConfigurationProperties(prefix = "qaechi.parser")
public record QaechiParserProperties(
        String baseUrl,
        String token,
        Duration requestTimeout,
        Duration pollInterval,
        Duration jobTimeout) {

    public QaechiParserProperties {
        if (baseUrl == null || baseUrl.isBlank()) baseUrl = "http://127.0.0.1:3100";
        if (requestTimeout == null) requestTimeout = Duration.ofSeconds(30);
        if (pollInterval == null) pollInterval = Duration.ofMillis(500);
        if (jobTimeout == null) jobTimeout = Duration.ofMinutes(10);
    }
}
