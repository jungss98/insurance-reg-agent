package com.insureg.unit;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.insureg.config.SecurityConfig;
import com.insureg.controller.ReportController;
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

@WebMvcTest(ReportController.class)
@Import(SecurityConfig.class)
class ReportControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    ObjectMapper objectMapper;

    @MockBean
    WorkflowService workflowService;

    @Test
    void start_returnsSessionId() throws Exception {
        when(workflowService.createSession(anyList(), any())).thenReturn("20260417-abcd1234");
        doNothing().when(workflowService).startWorkflow(anyString());

        mockMvc.perform(post("/api/start")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"keywords\":[\"실손보험\"]}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.session_id").value("20260417-abcd1234"));
    }

    @Test
    void start_rejectsEmptyKeywords() throws Exception {
        mockMvc.perform(post("/api/start")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"keywords\":[]}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void start_rejectsTooManyKeywords() throws Exception {
        mockMvc.perform(post("/api/start")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"keywords\":[\"a\",\"b\",\"c\",\"d\",\"e\",\"f\"]}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void getSession_returns404ForUnknown() throws Exception {
        when(workflowService.getSession("unknown")).thenReturn(Optional.empty());

        mockMvc.perform(get("/api/sessions/unknown"))
                .andExpect(status().isNotFound());
    }

    @Test
    void getSession_returnsStatusForKnown() throws Exception {
        WorkflowSession session = new WorkflowSession("20260417-abcd1234", List.of("실손보험"), null);
        session.setStatus(WorkflowStatus.HIL_1_PENDING);
        when(workflowService.getSession("20260417-abcd1234")).thenReturn(Optional.of(session));

        mockMvc.perform(get("/api/sessions/20260417-abcd1234"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("HIL_1_PENDING"))
                .andExpect(jsonPath("$.keywords[0]").value("실손보험"));
    }

    @Test
    void listSessions_returnsEmptyList() throws Exception {
        when(workflowService.getAllSessions()).thenReturn(List.of());

        mockMvc.perform(get("/api/sessions"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());
    }
}
