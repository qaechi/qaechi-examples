package io.github.qaechi.examples.qaechi;

import io.github.qaechi.examples.qaechi.QaechiModels.Extraction;
import io.github.qaechi.examples.qaechi.QaechiModels.FieldSpec;
import io.github.qaechi.examples.qaechi.QaechiModels.Job;
import io.github.qaechi.examples.qaechi.QaechiModels.JobRequest;
import java.net.http.HttpClient;
import java.time.Instant;
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * Client for the qaechi-parser service: POST /jobs, poll GET /jobs/{id}, then GET /results/{id}.
 * {@link #extract} does all three.
 */
@Component
public class QaechiParserClient {

    private final RestClient http;
    private final QaechiParserProperties props;

    public QaechiParserClient(QaechiParserProperties props) {
        if (props.token() == null || props.token().isBlank()) {
            throw new IllegalStateException("qaechi.parser.token (QAECHI_INTERNAL_TOKEN) is not set");
        }
        this.props = props;
        // HTTP/1.1: the JDK client otherwise asks plain-http servers to upgrade to HTTP/2 (h2c),
        // which uvicorn rejects, and the request body never arrives.
        HttpClient jdk = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(props.requestTimeout())
                .build();
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(jdk);
        factory.setReadTimeout(props.requestTimeout());
        this.http = RestClient.builder()
                .baseUrl(props.baseUrl())
                .defaultHeader("X-Internal-Token", props.token())
                .requestFactory(factory)
                .build();
    }

    public Job createJob(JobRequest request) {
        return http.post().uri("/jobs").contentType(MediaType.APPLICATION_JSON)
                .body(request).retrieve().body(Job.class);
    }

    public Job getJob(String jobId) {
        return http.get().uri("/jobs/{id}", jobId).retrieve().body(Job.class);
    }

    public Extraction getResult(String resultId) {
        return http.get().uri("/results/{id}", resultId).retrieve().body(Extraction.class);
    }

    public Job waitForJob(String jobId) throws InterruptedException {
        Instant deadline = Instant.now().plus(props.jobTimeout());
        while (true) {
            Job job = getJob(jobId);
            switch (job.status()) {
                case "succeeded" -> {
                    return job;
                }
                case "failed" -> throw new QaechiParserException("job " + jobId + " failed: " + job.error());
                default -> {
                    if (Instant.now().isAfter(deadline)) {
                        throw new QaechiParserException("job " + jobId + " still " + job.status());
                    }
                    Thread.sleep(props.pollInterval());
                }
            }
        }
    }

    public Extraction extract(String source, String docType, boolean lines, List<FieldSpec> fields)
            throws InterruptedException {
        Job job = createJob(new JobRequest(source, source, docType, fields, lines));
        Job done = waitForJob(job.jobId());
        return getResult(done.resultId());
    }

    public static class QaechiParserException extends RuntimeException {
        public QaechiParserException(String message) {
            super(message);
        }
    }
}
