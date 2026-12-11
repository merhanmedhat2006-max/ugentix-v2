import { realReportService } from './realReportService';
import type { ReportService } from './reportService';

/** The UI always talks to the backend: there is no mock service in this build. */
export const reportService: ReportService = realReportService;
