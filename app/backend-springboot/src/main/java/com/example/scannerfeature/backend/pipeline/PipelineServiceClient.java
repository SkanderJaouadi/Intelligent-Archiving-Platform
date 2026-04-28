package com.example.scannerfeature.backend.pipeline;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.*;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.util.UriComponentsBuilder;

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

/**
 * Pipeline Service Client - Calls the unified FastAPI pipeline service
 * that orchestrates all existing Python services (OCR, Chunk, Embedding, Storage)
 * Implements the two-step Human-in-the-Loop flow.
 */
@Slf4j
@Service
public class PipelineServiceClient {

    @Value("${service.pipeline.url:http://localhost:8082}")
    private String pipelineServiceUrl;

    private final RestTemplate restTemplate = new RestTemplate();

    /**
     * Step 1: Run OCR and return extracted text for Human-in-the-Loop
     * This pauses the pipeline and waits for user confirmation.
     */
    public OCRResult runOCR(
            MultipartFile file,
            String documentId,
            boolean useOrientation,
            boolean useUnwarp,
            boolean useLayout,
            boolean useFormat,
            boolean mergeTables) {

        String endpoint = pipelineServiceUrl + "/pipeline/ocr";

        try {
            MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
            body.add("file", new ByteArrayResource(file.getBytes()) {
                @Override
                public String getFilename() {
                    return file.getOriginalFilename();
                }
            });

            UriComponentsBuilder uriBuilder = UriComponentsBuilder.fromHttpUrl(endpoint)
                    .queryParam("document_id", documentId)
                    .queryParam("use_orientation", useOrientation)
                    .queryParam("use_unwarp", useUnwarp)
                    .queryParam("use_layout", useLayout)
                    .queryParam("use_format", useFormat)
                    .queryParam("use_merge_layout", mergeTables);

            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.MULTIPART_FORM_DATA);

            HttpEntity<MultiValueMap<String, Object>> requestEntity = new HttpEntity<>(body, headers);

            ResponseEntity<OCRResult> response = restTemplate.postForEntity(
                    uriBuilder.toUriString(), requestEntity, OCRResult.class);

            if (response.getBody() != null) {
                log.info("OCR completed for document: {}", documentId);
                return response.getBody();
            } else {
                throw new PipelineException("Pipeline service returned null response");
            }

        } catch (RestClientException | IOException e) {
            log.error("Failed to run OCR: {}", e.getMessage());
            throw new PipelineException("Failed to run OCR", e);
        }
    }

    /**
     * Step 2: User confirms/corrects OCR text and continues with indexing
     */
    public IndexingResult confirmAndIndex(
            String sessionId,
            String correctedText,
            int maxTokens,
            double overlapRatio) {

        String endpoint = pipelineServiceUrl + "/pipeline/confirm";

        try {
            log.info("Confirming and indexing for session: {}", sessionId);
            log.info("Corrected text length: {} chars", correctedText != null ? correctedText.length() : 0);
            
            // Build JSON request body
            Map<String, Object> requestBody = new HashMap<>();
            requestBody.put("session_id", sessionId);
            requestBody.put("corrected_text", correctedText != null ? correctedText : "");
            requestBody.put("max_tokens", maxTokens);
            requestBody.put("overlap_ratio", overlapRatio);

            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);

            HttpEntity<Map<String, Object>> requestEntity = new HttpEntity<>(requestBody, headers);

            ResponseEntity<IndexingResult> response = restTemplate.postForEntity(endpoint, requestEntity, IndexingResult.class);

            if (response.getBody() != null) {
                log.info("Indexing completed for session: {}", sessionId);
                return response.getBody();
            } else {
                throw new PipelineException("Pipeline service returned null response");
            }

        } catch (org.springframework.web.client.HttpClientErrorException e) {
            log.error("Pipeline service HTTP error: {} - {}", e.getStatusCode(), e.getResponseBodyAsString());
            throw new PipelineException("Pipeline service error: " + e.getResponseBodyAsString(), e);
        } catch (RestClientException e) {
            log.error("Failed to confirm and index: {}", e.getMessage());
            throw new PipelineException("Failed to confirm and index: " + e.getMessage(), e);
        }
    }

    /**
     * Query documents using the pipeline service
     */
    public QueryResult queryDocuments(String queryText, int topK, int rerankTopN) {
        String endpoint = pipelineServiceUrl + "/pipeline/query";

        try {
            UriComponentsBuilder uriBuilder = UriComponentsBuilder.fromHttpUrl(endpoint)
                    .queryParam("query_text", queryText)
                    .queryParam("top_k", topK)
                    .queryParam("rerank_top_n", rerankTopN);

            HttpEntity<Void> requestEntity = new HttpEntity<>(null, HttpHeaders.EMPTY);

            ResponseEntity<QueryResult> response = restTemplate.postForEntity(
                    uriBuilder.toUriString(), requestEntity, QueryResult.class);

            if (response.getBody() != null) {
                log.info("Query completed");
                return response.getBody();
            } else {
                throw new PipelineException("Pipeline service returned null response");
            }

        } catch (RestClientException e) {
            log.error("Failed to query documents: {}", e.getMessage());
            throw new PipelineException("Failed to query documents", e);
        }
    }

    @Data
    public static class OCRResult {
        private boolean success;
        @JsonProperty("session_id")
        private String sessionId;
        @JsonProperty("document_id")
        private String documentId;
        @JsonProperty("extracted_text")
        private String extractedText;
        private String message;
    }

    @Data
    public static class IndexingResult {
        private boolean success;
        @JsonProperty("session_id")
        private String sessionId;
        @JsonProperty("document_id")
        private String documentId;
        @JsonProperty("extracted_text")
        private String extractedText;
        @JsonProperty("human_in_loop")
        private boolean humanInLoop;
        @JsonProperty("steps_completed")
        private int stepsCompleted;
        @JsonProperty("chunks_created")
        private int chunksCreated;
        @JsonProperty("chunks_indexed")
        private int chunksIndexed;
        private StorageInfo storage;
        private String message;

        @Data
        public static class StorageInfo {
            private String documentBucket;
            private String chunksBucket;
        }
    }

    @Data
    public static class QueryResult {
        private boolean success;
        private String query;
        private int totalHits;
        private int returnedCount;
        private Object[] results;
        private String message;
    }

    public static class PipelineException extends RuntimeException {
        public PipelineException(String message) {
            super(message);
        }

        public PipelineException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
