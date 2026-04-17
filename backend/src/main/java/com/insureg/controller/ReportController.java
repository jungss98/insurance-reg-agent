package com.insureg.controller;

import com.insureg.domain.WorkflowSession;
import com.insureg.service.WorkflowService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@RestController
@RequestMapping("/api")
public class ReportController {

    private final WorkflowService workflowService;

    public ReportController(WorkflowService workflowService) {
        this.workflowService = workflowService;
    }

    @PostMapping("/start")
    public ResponseEntity<Map<String, Object>> start(@Valid @RequestBody StartRequest req) {
        String sessionId = workflowService.createSession(req.keywords(), req.agencies());
        workflowService.startWorkflow(sessionId);
        return ResponseEntity.ok(Map.of("session_id", sessionId));
    }

    @GetMapping("/sessions")
    public ResponseEntity<List<Map<String, Object>>> listSessions() {
        List<Map<String, Object>> list = workflowService.getAllSessions().stream()
                .sorted((a, b) -> b.getCreatedAt().compareTo(a.getCreatedAt()))
                .map(this::toMap)
                .collect(Collectors.toList());
        return ResponseEntity.ok(list);
    }

    @GetMapping("/sessions/{sessionId}")
    public ResponseEntity<Map<String, Object>> getSession(@PathVariable String sessionId) {
        return workflowService.getSession(sessionId)
                .map(s -> ResponseEntity.ok(toMap(s)))
                .orElseGet(() -> ResponseEntity.notFound().build());
    }

    private Map<String, Object> toMap(WorkflowSession s) {
        return Map.of(
                "session_id", s.getSessionId(),
                "keywords", s.getKeywords(),
                "status", s.getStatus().name(),
                "created_at", s.getCreatedAt().toString(),
                "error_message", s.getErrorMessage() != null ? s.getErrorMessage() : ""
        );
    }

    public record StartRequest(
            @NotEmpty @Size(min = 1, max = 5) List<@Size(max = 200) String> keywords,
            List<String> agencies
    ) {}
}
