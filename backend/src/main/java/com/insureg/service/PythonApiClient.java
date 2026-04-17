package com.insureg.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Component
public class PythonApiClient {

    private static final Logger log = LoggerFactory.getLogger(PythonApiClient.class);

    private final RestTemplate restTemplate;
    private final String baseUrl;

    public PythonApiClient(
            RestTemplate restTemplate,
            @Value("${app.python-service-url}") String baseUrl
    ) {
        this.restTemplate = restTemplate;
        this.baseUrl = baseUrl;
    }

    public Map<String, Object> crawl(String sessionId, List<String> keywords, List<String> agencies) {
        Map<String, Object> body = new HashMap<>();
        body.put("session_id", sessionId);
        body.put("keywords", keywords);
        if (agencies != null && !agencies.isEmpty()) {
            body.put("agencies", agencies);
        }
        return post("/crawl", body, sessionId);
    }

    public Map<String, Object> filter(String sessionId, List<String> keywords) {
        Map<String, Object> body = new HashMap<>();
        body.put("session_id", sessionId);
        body.put("keywords", keywords);
        return post("/filter", body, sessionId);
    }

    public Map<String, Object> generate(
            String sessionId,
            List<String> keywords,
            String revisionRequest,
            int revisionCount
    ) {
        Map<String, Object> body = new HashMap<>();
        body.put("session_id", sessionId);
        body.put("keywords", keywords);
        body.put("revision_count", revisionCount);
        if (revisionRequest != null) {
            body.put("revision_request", revisionRequest);
        }
        return post("/generate", body, sessionId);
    }

    public Map<String, Object> exportPdf(String sessionId) {
        Map<String, Object> body = new HashMap<>();
        body.put("session_id", sessionId);
        return post("/export-pdf", body, sessionId);
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> post(String path, Object body, String sessionId) {
        String url = baseUrl + path;
        log.info("Python API 호출 — session={} path={}", sessionId, path);
        try {
            ResponseEntity<Map> response = restTemplate.postForEntity(url, body, Map.class);
            return response.getBody() != null ? response.getBody() : Map.of();
        } catch (RestClientException e) {
            log.error("Python API 오류 — session={} path={} error={}", sessionId, path, e.getMessage());
            throw new PythonApiException("Python API 호출 실패 (" + path + "): " + e.getMessage(), e);
        }
    }

    public static class PythonApiException extends RuntimeException {
        public PythonApiException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
