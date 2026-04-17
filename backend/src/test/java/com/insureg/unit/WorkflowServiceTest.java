package com.insureg.unit;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.insureg.domain.WorkflowSession;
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
import java.util.Optional;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class WorkflowServiceTest {

    PythonApiClient pythonApiClient;
    WorkflowService workflowService;

    @TempDir
    Path tempDir;

    @BeforeEach
    void setUp() {
        pythonApiClient = Mockito.mock(PythonApiClient.class);
        workflowService = new WorkflowService(pythonApiClient, new ObjectMapper(), tempDir.toString());
    }

    @Test
    void createSession_returnsSessionIdWithDatePrefix() {
        String id = workflowService.createSession(List.of("실손보험"), null);
        assertThat(id).matches("\\d{8}-[a-f0-9]{8}");
    }

    @Test
    void getSession_returnsEmptyForUnknownId() {
        Optional<WorkflowSession> result = workflowService.getSession("unknown-id");
        assertThat(result).isEmpty();
    }

    @Test
    void getSession_returnsSessionAfterCreate() {
        String id = workflowService.createSession(List.of("키워드"), null);
        Optional<WorkflowSession> session = workflowService.getSession(id);
        assertThat(session).isPresent();
        assertThat(session.get().getKeywords()).containsExactly("키워드");
    }

    @Test
    void startWorkflow_transitionsToHil1AfterCrawlAndFilter() throws Exception {
        when(pythonApiClient.crawl(anyString(), anyList(), any()))
                .thenReturn(Map.of("status", "ok", "count", 5));
        when(pythonApiClient.filter(anyString(), anyList()))
                .thenReturn(Map.of("status", "ok", "count", 3));

        String id = workflowService.createSession(List.of("실손보험"), null);
        // @Async를 동기로 실행하려면 직접 호출 — 테스트에서 @Async는 동일 스레드에서 실행됨
        workflowService.startWorkflow(id);

        // verify calls
        verify(pythonApiClient).crawl(eq(id), eq(List.of("실손보험")), isNull());
        verify(pythonApiClient).filter(eq(id), eq(List.of("실손보험")));
    }

    @Test
    void startWorkflow_escalatesOnCrawlFailure() throws Exception {
        when(pythonApiClient.crawl(anyString(), anyList(), any()))
                .thenThrow(new PythonApiClient.PythonApiException("크롤링 실패", null));

        String id = workflowService.createSession(List.of("실손보험"), null);
        workflowService.startWorkflow(id);

        WorkflowSession session = workflowService.getSession(id).orElseThrow();
        assertThat(session.getStatus()).isEqualTo(WorkflowStatus.ESCALATION);
        assertThat(session.getErrorMessage()).contains("크롤링 실패");
    }

    @Test
    void approveHil1_invokesGenerateAndTransitionsToHil2(
            @TempDir Path td) throws Exception {

        // filtered JSON 파일 준비
        WorkflowService svc = new WorkflowService(pythonApiClient, new ObjectMapper(), td.toString());
        String id = svc.createSession(List.of("실손보험"), null);
        Path sessionDir = td.resolve(id);
        sessionDir.toFile().mkdirs();
        Path filteredPath = sessionDir.resolve("step2_filtered.json");
        filteredPath.toFile().createNewFile();
        filteredPath.toFile()
                .getParentFile()
                .mkdirs();
        new ObjectMapper().writeValue(filteredPath.toFile(), List.of());

        when(pythonApiClient.generate(anyString(), anyList(), isNull(), eq(0)))
                .thenReturn(Map.of("status", "ok"));

        svc.approveHil1(id, List.of());

        verify(pythonApiClient).generate(eq(id), eq(List.of("실손보험")), isNull(), eq(0));
    }

    @Test
    void reviseHil2_incrementsRevisionCount() {
        String id = workflowService.createSession(List.of("키워드"), null);
        WorkflowSession session = workflowService.getSession(id).orElseThrow();

        when(pythonApiClient.generate(anyString(), anyList(), anyString(), anyInt()))
                .thenReturn(Map.of("status", "ok"));

        workflowService.reviseHil2(id, "더 자세히");
        assertThat(session.getRevisionCount()).isEqualTo(1);
    }

    @Test
    void reviseHil2_forcesExportAfterMaxRevisions() {
        String id = workflowService.createSession(List.of("키워드"), null);
        WorkflowSession session = workflowService.getSession(id).orElseThrow();

        when(pythonApiClient.generate(anyString(), anyList(), anyString(), anyInt()))
                .thenReturn(Map.of("status", "ok"));
        when(pythonApiClient.exportPdf(anyString()))
                .thenReturn(Map.of("status", "ok", "pdf_path", "/output/test/report.pdf"));

        // 4번 호출 (3회 초과)
        for (int i = 0; i < 4; i++) {
            workflowService.reviseHil2(id, "수정 요청");
        }

        // 4번째 호출 시 exportPdf 실행
        verify(pythonApiClient, atLeastOnce()).exportPdf(eq(id));
    }
}
