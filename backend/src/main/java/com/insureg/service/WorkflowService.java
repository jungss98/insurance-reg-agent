package com.insureg.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.insureg.domain.FilteredDocument;
import com.insureg.domain.ReportDraft;
import com.insureg.domain.WorkflowSession;
import com.insureg.domain.WorkflowStatus;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collectors;

@Service
public class WorkflowService {

    private static final Logger log = LoggerFactory.getLogger(WorkflowService.class);
    private static final int MAX_HIL2_REVISIONS = 3;
    private static final DateTimeFormatter SESSION_DATE_FMT = DateTimeFormatter.ofPattern("yyyyMMdd");

    private final Map<String, WorkflowSession> sessions = new ConcurrentHashMap<>();
    private final Map<String, SseEmitter> emitters = new ConcurrentHashMap<>();

    private final PythonApiClient pythonApiClient;
    private final ObjectMapper objectMapper;
    private final Path outputDir;

    public WorkflowService(
            PythonApiClient pythonApiClient,
            ObjectMapper objectMapper,
            @Value("${app.output-dir}") String outputDir
    ) {
        this.pythonApiClient = pythonApiClient;
        this.objectMapper = objectMapper;
        this.outputDir = Path.of(outputDir);
    }

    public String createSession(List<String> keywords, List<String> agencies) {
        String sessionId = java.time.LocalDate.now().format(SESSION_DATE_FMT)
                + "-" + UUID.randomUUID().toString().substring(0, 8);
        WorkflowSession session = new WorkflowSession(sessionId, keywords, agencies);
        sessions.put(sessionId, session);
        return sessionId;
    }

    public SseEmitter registerEmitter(String sessionId) {
        SseEmitter emitter = new SseEmitter(Long.MAX_VALUE);
        emitters.put(sessionId, emitter);
        emitter.onCompletion(() -> emitters.remove(sessionId));
        emitter.onTimeout(() -> emitters.remove(sessionId));
        emitter.onError(e -> emitters.remove(sessionId));
        return emitter;
    }

    public Optional<WorkflowSession> getSession(String sessionId) {
        return Optional.ofNullable(sessions.get(sessionId));
    }

    public Collection<WorkflowSession> getAllSessions() {
        return sessions.values();
    }

    public List<FilteredDocument> getFilteredDocuments(String sessionId) throws IOException {
        Path path = outputDir.resolve(sessionId).resolve("step2_filtered.json");
        if (!Files.exists(path)) return List.of();
        byte[] bytes = Files.readAllBytes(path);
        return objectMapper.readValue(bytes, new TypeReference<>() {});
    }

    public ReportDraft getReportDraft(String sessionId) throws IOException {
        WorkflowSession session = sessions.get(sessionId);
        if (session == null) throw new IllegalArgumentException("세션 없음: " + sessionId);
        Path path = outputDir.resolve(sessionId).resolve("step4_report.md");
        if (!Files.exists(path)) return null;
        String content = Files.readString(path);
        return new ReportDraft(sessionId, content, session.getRevisionCount());
    }

    @Async
    public void startWorkflow(String sessionId) {
        WorkflowSession session = sessions.get(sessionId);
        if (session == null) return;

        try {
            // Step 1: 크롤링
            session.setStatus(WorkflowStatus.STEP_1_RUNNING);
            sendEvent(sessionId, "step_start", Map.of("step", 1, "message", "규제 문서 수집 중..."));

            pythonApiClient.crawl(sessionId, session.getKeywords(),
                    session.getAgencies().isEmpty() ? null : session.getAgencies());
            sendEvent(sessionId, "step_complete", Map.of("step", 1));

            // Step 2: 관련성 선별
            session.setStatus(WorkflowStatus.STEP_2_RUNNING);
            sendEvent(sessionId, "step_start", Map.of("step", 2, "message", "관련성 선별 중..."));

            Map<String, Object> filterResult = pythonApiClient.filter(sessionId, session.getKeywords());
            sendEvent(sessionId, "step_complete", Map.of("step", 2, "count", filterResult.getOrDefault("count", 0)));

            // HIL #1 대기
            session.setStatus(WorkflowStatus.HIL_1_PENDING);
            sendEvent(sessionId, "hil_1_ready", Map.of("session_id", sessionId));

        } catch (Exception e) {
            handleError(session, e);
        }
    }

    @Async
    public void approveHil1(String sessionId, List<String> excludedUrls) {
        WorkflowSession session = sessions.get(sessionId);
        if (session == null) return;

        try {
            // 제외 URL 반영: step2_filtered.json에서 제외 문서 삭제
            if (!excludedUrls.isEmpty()) {
                applyExclusions(sessionId, excludedUrls);
            }

            // Step 4: 요약 생성
            session.setStatus(WorkflowStatus.STEP_4_RUNNING);
            sendEvent(sessionId, "step_start", Map.of("step", 4, "message", "리포트 생성 중..."));

            pythonApiClient.generate(sessionId, session.getKeywords(), null, 0);
            sendEvent(sessionId, "step_complete", Map.of("step", 4));

            // HIL #2 대기
            session.setStatus(WorkflowStatus.HIL_2_PENDING);
            sendEvent(sessionId, "hil_2_ready", Map.of("session_id", sessionId));

        } catch (Exception e) {
            handleError(session, e);
        }
    }

    @Async
    public void approveHil2(String sessionId) {
        WorkflowSession session = sessions.get(sessionId);
        if (session == null) return;

        try {
            runExportPdf(session);
        } catch (Exception e) {
            handleError(session, e);
        }
    }

    @Async
    public void reviseHil2(String sessionId, String revisionRequest) {
        WorkflowSession session = sessions.get(sessionId);
        if (session == null) return;

        session.incrementRevisionCount();

        if (session.getRevisionCount() > MAX_HIL2_REVISIONS) {
            // 3회 초과 — 현재 버전으로 강제 PDF 생성
            log.warn("HIL #2 최대 수정 횟수 초과 — 현재 버전으로 PDF 생성. session={}", sessionId);
            sendEvent(sessionId, "hil_2_max_revision",
                    Map.of("message", "최대 수정 횟수를 초과하였습니다. 현재 버전으로 PDF를 생성합니다."));
            try {
                runExportPdf(session);
            } catch (Exception e) {
                handleError(session, e);
            }
            return;
        }

        try {
            session.setStatus(WorkflowStatus.STEP_4_RUNNING);
            sendEvent(sessionId, "step_start", Map.of("step", 4, "message", "리포트 재생성 중..."));

            pythonApiClient.generate(sessionId, session.getKeywords(), revisionRequest, session.getRevisionCount());
            sendEvent(sessionId, "step_complete", Map.of("step", 4));

            session.setStatus(WorkflowStatus.HIL_2_PENDING);
            sendEvent(sessionId, "hil_2_ready", Map.of("session_id", sessionId));

        } catch (Exception e) {
            handleError(session, e);
        }
    }

    private void runExportPdf(WorkflowSession session) {
        String sessionId = session.getSessionId();
        session.setStatus(WorkflowStatus.STEP_6_RUNNING);
        sendEvent(sessionId, "step_start", Map.of("step", 6, "message", "PDF 변환 중..."));

        Map<String, Object> result = pythonApiClient.exportPdf(sessionId);
        String pdfPath = (String) result.get("pdf_path");

        session.setStatus(WorkflowStatus.COMPLETED);
        sendEvent(sessionId, "completed", Map.of("session_id", sessionId, "pdf_path", pdfPath != null ? pdfPath : ""));
    }

    private void applyExclusions(String sessionId, List<String> excludedUrls) throws IOException {
        Path filteredPath = outputDir.resolve(sessionId).resolve("step2_filtered.json");
        List<FilteredDocument> docs = objectMapper.readValue(
                filteredPath.toFile(), new TypeReference<>() {});

        Set<String> excluded = new HashSet<>(excludedUrls);
        List<FilteredDocument> kept = docs.stream()
                .filter(d -> !excluded.contains(d.getUrl()))
                .collect(Collectors.toList());

        objectMapper.writeValue(filteredPath.toFile(), kept);
        log.info("HIL #1 제외 적용 — session={} 제외={}건 유지={}건", sessionId, excludedUrls.size(), kept.size());
    }

    private void handleError(WorkflowSession session, Exception e) {
        log.error("워크플로우 오류 — session={} error={}", session.getSessionId(), e.getMessage(), e);
        session.setStatus(WorkflowStatus.ESCALATION);
        session.setErrorMessage(e.getMessage());
        sendEvent(session.getSessionId(), "escalation",
                Map.of("message", e.getMessage() != null ? e.getMessage() : "알 수 없는 오류"));
    }

    private void sendEvent(String sessionId, String event, Object data) {
        SseEmitter emitter = emitters.get(sessionId);
        if (emitter == null) return;
        try {
            String json = objectMapper.writeValueAsString(data);
            emitter.send(SseEmitter.event().name(event).data(json));
        } catch (IOException e) {
            log.warn("SSE 전송 실패 — session={} event={}", sessionId, event);
            emitters.remove(sessionId);
        }
    }
}
