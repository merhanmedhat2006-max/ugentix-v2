import { api } from '../http';
import { call } from '../errors';
import type { ReportDetails, ReportListItem } from '../../types/report';
import type { ReportService } from './reportService';

export const realReportService: ReportService = {
  mode: 'real',
  listReports: () => call(() => api<ReportListItem[]>('/reports')),
  getReport: (id) => call(() => api<ReportDetails>(`/reports/${encodeURIComponent(id)}`)),
};
