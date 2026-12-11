import { realAnalyticsService } from './realAnalyticsService';
import type { AnalyticsService } from './analyticsService';

/** The UI always talks to the backend: there is no mock service in this build. */
export const analyticsService: AnalyticsService = realAnalyticsService;
