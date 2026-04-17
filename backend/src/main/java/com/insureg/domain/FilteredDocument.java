package com.insureg.domain;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(ignoreUnknown = true)
public class FilteredDocument {

    private String agency;
    private String title;
    private String url;

    @JsonProperty("published_date")
    private String publishedDate;

    @JsonProperty("enforcement_date")
    private String enforcementDate;

    @JsonProperty("doc_type")
    private String docType;

    @JsonProperty("relevance_score")
    private Double relevanceScore;

    @JsonProperty("relevance_reason")
    private String relevanceReason;

    public String getAgency() { return agency; }
    public void setAgency(String agency) { this.agency = agency; }

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }

    public String getUrl() { return url; }
    public void setUrl(String url) { this.url = url; }

    public String getPublishedDate() { return publishedDate; }
    public void setPublishedDate(String publishedDate) { this.publishedDate = publishedDate; }

    public String getEnforcementDate() { return enforcementDate; }
    public void setEnforcementDate(String enforcementDate) { this.enforcementDate = enforcementDate; }

    public String getDocType() { return docType; }
    public void setDocType(String docType) { this.docType = docType; }

    public Double getRelevanceScore() { return relevanceScore; }
    public void setRelevanceScore(Double relevanceScore) { this.relevanceScore = relevanceScore; }

    public String getRelevanceReason() { return relevanceReason; }
    public void setRelevanceReason(String relevanceReason) { this.relevanceReason = relevanceReason; }
}
