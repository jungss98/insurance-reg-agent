package com.insureg.domain;

public class ReportDraft {

    private final String sessionId;
    private final String markdownContent;
    private final int revisionCount;

    public ReportDraft(String sessionId, String markdownContent, int revisionCount) {
        this.sessionId = sessionId;
        this.markdownContent = markdownContent;
        this.revisionCount = revisionCount;
    }

    public String getSessionId() { return sessionId; }
    public String getMarkdownContent() { return markdownContent; }
    public int getRevisionCount() { return revisionCount; }
}
