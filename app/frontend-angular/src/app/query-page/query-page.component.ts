import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { InputTextModule } from 'primeng/inputtext';
import { MessageService } from 'primeng/api';
import { ToastModule } from 'primeng/toast';
import { ProgressBarModule } from 'primeng/progressbar';
import { PipelineApiService } from '../pipeline-api.service';
import { QueryRequest, QueryResult, DocumentDetails } from '../models';

@Component({
  selector: 'app-query-page',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    ButtonModule,
    CardModule,
    InputTextModule,
    ToastModule,
    ProgressBarModule
  ],
  templateUrl: './query-page.component.html',
  styleUrls: ['./query-page.component.css']
})
export class QueryPageComponent implements OnInit {
  queryText = '';
  topK = 50;
  rerankTopN = 5;
  
  isLoading = false;
  queryResult: QueryResult | null = null;
  errorMessage = '';
  
  // Selected document for viewing
  selectedDocument: DocumentDetails | null = null;
  isDocumentViewerOpen = false;

  constructor(
    private readonly pipelineApiService: PipelineApiService,
    private readonly messageService: MessageService,
    private readonly router: Router
  ) {}

  ngOnInit(): void {
  }

  onQuery(): void {
    if (!this.queryText.trim()) {
      this.messageService.add({
        severity: 'warn',
        summary: 'Warning',
        detail: 'Please enter a query text'
      });
      return;
    }

    this.isLoading = true;
    this.errorMessage = '';
    this.queryResult = null;
    this.selectedDocument = null;

    const request: QueryRequest = {
      queryText: this.queryText,
      topK: this.topK,
      rerankTopN: this.rerankTopN
    };

    this.pipelineApiService.queryDocuments(request).subscribe({
      next: (result) => {
        this.isLoading = false;
        this.queryResult = result;
        
        if (result.success) {
          this.messageService.add({
            severity: 'success',
            summary: 'Success',
            detail: `Query completed. Found ${result.totalHits} results, returning ${result.returnedCount}`
          });
        } else {
          this.errorMessage = result.message;
          this.messageService.add({
            severity: 'error',
            summary: 'Error',
            detail: result.message
          });
        }
      },
      error: (error) => {
        this.isLoading = false;
        this.errorMessage = 'Failed to execute query: ' + error.message;
        this.messageService.add({
          severity: 'error',
          summary: 'Error',
          detail: 'Failed to execute query'
        });
      }
    });
  }

  viewDocument(doc: DocumentDetails): void {
    this.selectedDocument = doc;
    this.isDocumentViewerOpen = true;
    
    // If highlighted text doesn't have yellow highlighting, add it
    if (doc.highlightedText && !doc.highlightedText.includes('background-color')) {
      this.selectedDocument.highlightedText = 
        `<span style="background-color: #ffff00; padding: 2px 4px;">${doc.highlightedText}</span>`;
    }
  }

  closeDocumentViewer(): void {
    this.isDocumentViewerOpen = false;
    this.selectedDocument = null;
  }

  goToScanPage(): void {
    this.router.navigate(['/']);
  }
}