package com.insureg.unit;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.insureg.config.SecurityConfig;
import com.insureg.controller.HilController;
import com.insureg.domain.FilteredDocument;
import com.insureg.domain.ReportDraft;
import com.insureg.domain.WorkflowSession;
import com.insureg.domain.WorkflowStatus;
import com.insureg.service.WorkflowService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;
import java.util.Optional;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(HilController.class)
@Import(SecurityConfig.class)
class HilControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    ObjectMapper objectMapper;

    @MockBean
    WorkflowService workflowService;

    private WorkflowSession hil1Session() {
        WorkflowSession s = new WorkflowSession("sess-1", List.of("실손보험"), null);
        s.setStatus(WorkflowStatus.HIL_1_PENDING);
        return s;
    }

    private WorkflowSession hil2Session() {
        WorkflowSession s = new WorkflowSession("sess-2", List.of("실손보험"), null);
        s.setStatus(WorkflowStatus.HIL_2_PENDING);
        return s;
    }

    @Test
    void getFilteredDocs_returnsDocumentsInHil1State() throws Exception {
        FilteredDocument doc = new FilteredDocument();
        doc.setTitle("실손보험 개정");
        doc.setUrl("https://www.fsc.go.kr/detail/1");
        doc.setAgency("금융위원회");
        doc.setPublishedDate("2026-01-15");

        when(workflowService.getSession("sess-1")).thenReturn(Optional.of(hil1Session()));
        when(workflowService.getFilteredDocuments("sess-1")).thenReturn(List.of(doc));

        mockMvc.perform(get("/api/hil/1/sess-1/documents"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].title").value("실손보험 개정"));
    }

    @Test
    void getFilteredDocs_returns404WhenNotHil1() throws Exception {
        WorkflowSession s = new WorkflowSession("sess-x", List.of("k"), null);
        s.setStatus(WorkflowStatus.STEP_4_RUNNING);
        when(workflowService.getSession("sess-x")).thenReturn(Optional.of(s));

        mockMvc.perform(get("/api/hil/1/sess-x/documents"))
                .andExpect(status().isNotFound());
    }

    @Test
    void approveHil1_callsService() throws Exception {
        when(workflowService.getSession("sess-1")).thenReturn(Optional.of(hil1Session()));
        doNothing().when(workflowService).approveHil1(anyString(), anyList());

        mockMvc.perform(post("/api/hil/1/sess-1/approve")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"excludedUrls\":[]}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("processing"));

        verify(workflowService).approveHil1(eq("sess-1"), eq(List.of()));
    }

    @Test
    void getDraft_returnsReportInHil2State() throws Exception {
        ReportDraft draft = new ReportDraft("sess-2", "# 리포트\n내용", 0);
        when(workflowService.getSession("sess-2")).thenReturn(Optional.of(hil2Session()));
        when(workflowService.getReportDraft("sess-2")).thenReturn(draft);

        mockMvc.perform(get("/api/hil/2/sess-2/draft"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.markdownContent").value("# 리포트\n내용"));
    }

    @Test
    void approveHil2_callsService() throws Exception {
        when(workflowService.getSession("sess-2")).thenReturn(Optional.of(hil2Session()));
        doNothing().when(workflowService).approveHil2(anyString());

        mockMvc.perform(post("/api/hil/2/sess-2/approve")
                        .contentType(MediaType.APPLICATION_JSON))
                .andExpect(status().isOk());

        verify(workflowService).approveHil2("sess-2");
    }

    @Test
    void reviseHil2_callsServiceWithRevisionRequest() throws Exception {
        when(workflowService.getSession("sess-2")).thenReturn(Optional.of(hil2Session()));
        doNothing().when(workflowService).reviseHil2(anyString(), anyString());

        mockMvc.perform(post("/api/hil/2/sess-2/revise")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"revisionRequest\":\"더 자세히\"}"))
                .andExpect(status().isOk());

        verify(workflowService).reviseHil2("sess-2", "더 자세히");
    }
}
