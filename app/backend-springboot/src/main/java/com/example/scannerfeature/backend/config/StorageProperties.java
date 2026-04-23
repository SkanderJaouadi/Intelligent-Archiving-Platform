package com.example.scannerfeature.backend.config;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.storage")
public class StorageProperties {

    @NotBlank
    private String scanFolder = "C:/app/scanned-documents";

    public String getScanFolder() {
        return scanFolder;
    }

    public void setScanFolder(String scanFolder) {
        this.scanFolder = scanFolder;
    }
}
