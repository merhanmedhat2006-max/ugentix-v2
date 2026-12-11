import { realIssueService } from './realIssueService';
import type { IssueService } from './issueService';

/** The UI always talks to the backend: there is no mock service in this build. */
export const issueService: IssueService = realIssueService;
