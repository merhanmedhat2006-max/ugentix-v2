import type { ReportDetails, ReportListItem } from '../../types/report';

export interface ReportService {
  readonly mode: 'mock' | 'real';
  listReports(): Promise<ReportListItem[]>;
  getReport(report_id: string): Promise<ReportDetails>;
}
