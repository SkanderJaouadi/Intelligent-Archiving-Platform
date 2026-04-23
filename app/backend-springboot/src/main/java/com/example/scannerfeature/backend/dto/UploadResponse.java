package com.example.scannerfeature.backend.dto;

import java.time.OffsetDateTime;
import java.util.Optional;

public record UploadResponse(
        boolean success,
        String storedFileName,
        String contentType,
        long fileSize,
        OffsetDateTime storedAt,
        String scannerId,
        String provider,
        Optional<String> errorMessage
) {
}
