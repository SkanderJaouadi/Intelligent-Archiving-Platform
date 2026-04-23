package com.example.scannerfeature.backend.config;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.nio.file.Paths;

@Validated
@ConfigurationProperties(prefix = "app.storage")
public class StorageProperties {

    @NotBlank
    private String scanFolder = Paths.get(System.getProperty("user.home"), "scanned-documents").toString();

    public String getScanFolder() {
        return scanFolder;
    }

    public void setScanFolder(String scanFolder) {
        this.scanFolder = scanFolder;
    }
}
