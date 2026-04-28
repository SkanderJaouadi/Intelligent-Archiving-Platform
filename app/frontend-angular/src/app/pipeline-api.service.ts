import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, throwError } from 'rxjs';
import { catchError } from 'rxjs/operators';
import { IndexingRequest, IndexingResult, QueryRequest, QueryResult } from './models';

@Injectable({ providedIn: 'root' })
export class PipelineApiService {
  private readonly baseUrl = '/api/documents';

  constructor(private readonly http: HttpClient) {}

  // Step 1: Run OCR and return extracted text for Human-in-the-Loop
  runOCR(file: File, documentId: string, request: IndexingRequest): Observable<any> {
    const formData = new FormData();
    formData.append('file', file, file.name);
    
    const params = new HttpParams()
      .set('document_id', documentId)
      .set('use_orientation', request.ocrConfig?.useDocOrientationClassify ?? true)
      .set('use_unwarp', request.ocrConfig?.useDocUnwarping ?? true)
      .set('use_layout', request.ocrConfig?.useLayoutDetection ?? true)
      .set('use_format', request.ocrConfig?.formatBlockContent ?? true);

    return this.http.post<any>(`${this.baseUrl}/index`, formData, { params });
  }

  // Step 2: Confirm OCR results and continue with chunking + indexing
  confirmAndIndex(sessionId: string, correctedText: string, request: IndexingRequest): Observable<IndexingResult> {
    console.log('[API] confirmAndIndex called with sessionId:', sessionId);
    console.log('[API] Corrected text length:', correctedText?.length);
    
    // Use JSON body instead of URL params to handle large text properly
    const body = {
      session_id: sessionId,
      corrected_text: correctedText,
      max_tokens: request.chunkConfig?.maxTokens ?? 500,
      overlap_ratio: request.chunkConfig?.overlapRatio ?? 0.2
    };

    console.log('[API] POST /api/documents/confirm with body:', { sessionId, textLength: correctedText.length });
    
    return this.http.post<IndexingResult>(`${this.baseUrl}/confirm`, body).pipe(
      catchError((error) => {
        console.error('[API] confirmAndIndex error:', error);
        return throwError(() => error);
      })
    );
  }

  queryDocuments(request: QueryRequest): Observable<QueryResult> {
    return this.http.post<QueryResult>(`${this.baseUrl}/query`, request);
  }
}
