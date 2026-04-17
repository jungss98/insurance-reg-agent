package com.insureg.domain;

import java.time.Instant;
import java.util.List;

public class WorkflowSession {

    private final String sessionId;
    private final List<String> keywords;
    private final List<String> agencies;
    private final Instant createdAt;

    private volatile WorkflowStatus status;
    private volatile String errorMessage;
    private volatile int revisionCount;

    public WorkflowSession(String sessionId, List<String> keywords, List<String> agencies) {
        this.sessionId = sessionId;
        this.keywords = List.copyOf(keywords);
        this.agencies = agencies != null ? List.copyOf(agencies) : List.of();
        this.createdAt = Instant.now();
        this.status = WorkflowStatus.STEP_1_RUNNING;
    }

    public String getSessionId() { return sessionId; }
    public List<String> getKeywords() { return keywords; }
    public List<String> getAgencies() { return agencies; }
    public Instant getCreatedAt() { return createdAt; }
    public WorkflowStatus getStatus() { return status; }
    public String getErrorMessage() { return errorMessage; }
    public int getRevisionCount() { return revisionCount; }

    public void setStatus(WorkflowStatus status) { this.status = status; }
    public void setErrorMessage(String msg) { this.errorMessage = msg; }
    public void incrementRevisionCount() { this.revisionCount++; }
}
