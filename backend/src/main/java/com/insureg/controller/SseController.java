package com.insureg.controller;

import com.insureg.service.WorkflowService;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
@RequestMapping("/api/sse")
public class SseController {

    private final WorkflowService workflowService;

    public SseController(WorkflowService workflowService) {
        this.workflowService = workflowService;
    }

    @GetMapping(value = "/{sessionId}", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter subscribe(@PathVariable String sessionId) {
        return workflowService.registerEmitter(sessionId);
    }
}
