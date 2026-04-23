package com.example.scannerfeature.backend.controller;

import com.example.scannerfeature.backend.dto.BackendHealthResponse;
import com.example.scannerfeature.backend.dto.StoredDocumentSummary;
import com.example.scannerfeature.backend.dto.StorageResult;
import com.example.scannerfeature.backend.dto.UploadResponse;
import com.example.scannerfeature.backend.service.DocumentStorageService;
import com.example.scannerfeature.backend.exception.InvalidUploadException;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Validated
@RestController
@RequestMapping("/api/documents")
public class DocumentController {

    private final DocumentStorageService documentStorageService;

    public DocumentController(DocumentStorageService documentStorageService) {
        this.documentStorageService = documentStorageService;
    }

    @GetMapping("/health")
    public ResponseEntity<BackendHealthResponse> getHealth() {
        return ResponseEntity.ok(documentStorageService.getStorageHealth());
    }

    @GetMapping("/recent")
    public ResponseEntity<List<StoredDocumentSummary>> listRecentDocuments(
            @RequestParam(value = "limit", defaultValue = "8") @Min(1) @Max(100) int limit) {
        return ResponseEntity.ok(documentStorageService.listRecentDocuments(limit));
    }

    @PostMapping(value = "/upload", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ResponseEntity<UploadResponse> uploadDocument(
            @RequestPart("file") MultipartFile file,
            @RequestParam("originalFileName") @NotBlank String originalFileName,
            @RequestParam(value = "contentType", required = false) String contentType,
            @RequestParam Map<String, String> requestParams) {

        if (file.isEmpty()) {
            throw new InvalidUploadException("Uploaded file is empty.");
        }

        Map<String, String> metadata = new HashMap<>(requestParams);
        metadata.remove("originalFileName");
        metadata.remove("contentType");

        StorageResult result = documentStorageService.store(file, originalFileName, contentType, metadata);
        return ResponseEntity.ok(new UploadResponse(
                true,
                result.storedFileName(),
                result.contentType(),
                result.fileSize(),
                result.storedAt(),
                metadata.get("scannerId"),
                metadata.get("provider"),
                null));
    }
}
