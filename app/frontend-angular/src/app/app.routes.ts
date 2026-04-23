import { Routes } from '@angular/router';
import { ScannerPageComponent } from './scanner-page/scanner-page.component';

export const routes: Routes = [
  {
    path: '',
    component: ScannerPageComponent,
    title: 'Document Scanner'
  },
  {
    path: '**',
    redirectTo: ''
  }
];
