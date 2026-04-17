package com.insureg.controller;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.io.File;
import java.nio.file.Path;

@RestController
@RequestMapping("/api/download")
public class DownloadController {

    private final Path outputDir;

    public DownloadController(@Value("${app.output-dir}") String outputDir) {
        this.outputDir = Path.of(outputDir);
    }

    @GetMapping("/{sessionId}")
    public ResponseEntity<Resource> downloadPdf(@PathVariable String sessionId) {
        // session-id는 날짜+uuid 형식 — 경로 순회 방지
        if (sessionId.contains("..") || sessionId.contains("/") || sessionId.contains("\\")) {
            return ResponseEntity.badRequest().build();
        }
        File pdf = outputDir.resolve(sessionId).resolve("report_final.pdf").toFile();
        if (!pdf.exists() || !pdf.isFile()) {
            return ResponseEntity.notFound().build();
        }
        Resource resource = new FileSystemResource(pdf);
        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_PDF)
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        "attachment; filename=\"report_" + sessionId + ".pdf\"")
                .body(resource);
    }
}
