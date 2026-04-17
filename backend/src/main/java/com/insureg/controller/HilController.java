package com.insureg.controller;

import com.insureg.domain.FilteredDocument;
import com.insureg.domain.ReportDraft;
import com.insureg.domain.WorkflowSession;
import com.insureg.domain.WorkflowStatus;
import com.insureg.service.WorkflowService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.io.IOException;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/hil")
public class HilController {

    private final WorkflowService workflowService;

    public HilController(WorkflowService workflowService) {
        this.workflowService = workflowService;
    }

    @GetMapping("/1/{sessionId}/documents")
    public ResponseEntity<List<FilteredDocument>> getFilteredDocs(@PathVariable String sessionId) throws IOException {
        var opt = workflowService.getSession(sessionId)
                .filter(s -> s.getStatus() == WorkflowStatus.HIL_1_PENDING);
        if (opt.isEmpty()) return ResponseEntity.notFound().build();
        return ResponseEntity.ok(workflowService.getFilteredDocuments(sessionId));
    }

    @PostMapping("/1/{sessionId}/approve")
    public ResponseEntity<Map<String, String>> approveHil1(
            @PathVariable String sessionId,
            @Valid @RequestBody Hil1ApproveRequest req
    ) {
        WorkflowSession session = workflowService.getSession(sessionId)
                .filter(s -> s.getStatus() == WorkflowStatus.HIL_1_PENDING)
                .orElseThrow(() -> new IllegalStateException("HIL #1 대기 상태가 아닙니다."));

        workflowService.approveHil1(sessionId, req.excludedUrls() != null ? req.excludedUrls() : List.of());
        return ResponseEntity.ok(Map.of("status", "processing"));
    }

    @GetMapping("/2/{sessionId}/draft")
    public ResponseEntity<ReportDraft> getDraft(@PathVariable String sessionId) throws IOException {
        var opt = workflowService.getSession(sessionId)
                .filter(s -> s.getStatus() == WorkflowStatus.HIL_2_PENDING);
        if (opt.isEmpty()) return ResponseEntity.notFound().build();
        ReportDraft draft = workflowService.getReportDraft(sessionId);
        return draft != null ? ResponseEntity.ok(draft) : ResponseEntity.notFound().build();
    }

    @PostMapping("/2/{sessionId}/approve")
    public ResponseEntity<Map<String, String>> approveHil2(@PathVariable String sessionId) {
        workflowService.getSession(sessionId)
                .filter(s -> s.getStatus() == WorkflowStatus.HIL_2_PENDING)
                .orElseThrow(() -> new IllegalStateException("HIL #2 대기 상태가 아닙니다."));

        workflowService.approveHil2(sessionId);
        return ResponseEntity.ok(Map.of("status", "processing"));
    }

    @PostMapping("/2/{sessionId}/revise")
    public ResponseEntity<Map<String, String>> reviseHil2(
            @PathVariable String sessionId,
            @Valid @RequestBody Hil2ReviseRequest req
    ) {
        workflowService.getSession(sessionId)
                .filter(s -> s.getStatus() == WorkflowStatus.HIL_2_PENDING)
                .orElseThrow(() -> new IllegalStateException("HIL #2 대기 상태가 아닙니다."));

        workflowService.reviseHil2(sessionId, req.revisionRequest());
        return ResponseEntity.ok(Map.of("status", "processing"));
    }

    public record Hil1ApproveRequest(List<String> excludedUrls) {}

    public record Hil2ReviseRequest(@Size(max = 500) String revisionRequest) {}
}
