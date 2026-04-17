package com.insureg.integration;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.insureg.domain.WorkflowStatus;
import com.insureg.service.PythonApiClient;
import com.insureg.service.WorkflowService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.mockito.Mockito;

import java.nio.file.Path;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class WorkflowIntegrationTest {

    PythonApiClient mockPythonApi;
    WorkflowService workflowService;

    @TempDir
    Path tempDir;

    @BeforeEach
    void setUp() {
        mockPythonApi = Mockito.mock(PythonApiClient.class);
        workflowService = new WorkflowService(mockPythonApi, new ObjectMapper(), tempDir.toString());
    }

    @Test
    void step1_to_hil1_flow() {
        when(mockPythonApi.crawl(anyString(), anyList(), any()))
                .thenReturn(Map.of("status", "ok", "count", 5));
        when(mockPythonApi.filter(anyString(), anyList()))
                .thenReturn(Map.of("status", "ok", "count", 2));

        String sessionId = workflowService.createSession(List.of("실손보험"), null);
        workflowService.startWorkflow(sessionId);

        verify(mockPythonApi).crawl(eq(sessionId), eq(List.of("실손보험")), isNull());
        verify(mockPythonApi).filter(eq(sessionId), eq(List.of("실손보험")));

        var session = workflowService.getSession(sessionId).orElseThrow();
        assertThat(session.getStatus()).isEqualTo(WorkflowStatus.HIL_1_PENDING);
    }

    @Test
    void full_workflow_step1_to_completed() throws Exception {
        // step2_filtered.json 파일 준비
        String sessionId = workflowService.createSession(List.of("실손보험"), null);
        Path sessionDir = tempDir.resolve(sessionId);
        sessionDir.toFile().mkdirs();
        Path filteredPath = sessionDir.resolve("step2_filtered.json");
        new ObjectMapper().writeValue(filteredPath.toFile(), List.of());

        when(mockPythonApi.crawl(anyString(), anyList(), any()))
                .thenReturn(Map.of("status", "ok", "count", 5));
        when(mockPythonApi.filter(anyString(), anyList()))
                .thenReturn(Map.of("status", "ok", "count", 2));
        when(mockPythonApi.generate(anyString(), anyList(), isNull(), eq(0)))
                .thenReturn(Map.of("status", "ok"));
        when(mockPythonApi.exportPdf(anyString()))
                .thenReturn(Map.of("status", "ok", "pdf_path", "/output/report.pdf"));

        // Step 1~2
        workflowService.startWorkflow(sessionId);

        // HIL #1 승인
        workflowService.approveHil1(sessionId, List.of());

        // HIL #2 승인
        workflowService.approveHil2(sessionId);

        var session = workflowService.getSession(sessionId).orElseThrow();
        assertThat(session.getStatus()).isEqualTo(WorkflowStatus.COMPLETED);

        verify(mockPythonApi).exportPdf(sessionId);
    }

    @Test
    void hil2_revision_then_approve() throws Exception {
        String sessionId = workflowService.createSession(List.of("실손보험"), null);
        Path sessionDir = tempDir.resolve(sessionId);
        sessionDir.toFile().mkdirs();
        Path filteredPath = sessionDir.resolve("step2_filtered.json");
        new ObjectMapper().writeValue(filteredPath.toFile(), List.of());

        when(mockPythonApi.crawl(any(), any(), any())).thenReturn(Map.of("status", "ok", "count", 1));
        when(mockPythonApi.filter(any(), any())).thenReturn(Map.of("status", "ok", "count", 1));
        when(mockPythonApi.generate(any(), any(), any(), anyInt())).thenReturn(Map.of("status", "ok"));
        when(mockPythonApi.exportPdf(any())).thenReturn(Map.of("status", "ok", "pdf_path", "/output/r.pdf"));

        workflowService.startWorkflow(sessionId);
        workflowService.approveHil1(sessionId, List.of());

        // HIL #2 수정 1회
        workflowService.reviseHil2(sessionId, "더 자세히");
        verify(mockPythonApi).generate(eq(sessionId), any(), eq("더 자세히"), eq(1));

        // 승인
        workflowService.approveHil2(sessionId);
        assertThat(workflowService.getSession(sessionId).orElseThrow().getStatus())
                .isEqualTo(WorkflowStatus.COMPLETED);
    }

    @Test
    void escalation_when_crawl_fails() {
        when(mockPythonApi.crawl(any(), any(), any()))
                .thenThrow(new PythonApiClient.PythonApiException("크롤 오류", null));

        String sessionId = workflowService.createSession(List.of("키워드"), null);
        workflowService.startWorkflow(sessionId);

        assertThat(workflowService.getSession(sessionId).orElseThrow().getStatus())
                .isEqualTo(WorkflowStatus.ESCALATION);
    }
}
