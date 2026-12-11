import { api } from '../http';
import { call } from '../errors';
import type { IssueDetails, IssueListItem } from '../../types/report';
import type { IssueService } from './issueService';

export const realIssueService: IssueService = {
  mode: 'real',
  listIssues: () => call(() => api<IssueListItem[]>('/issues')),
  getIssue: (id) => call(() => api<IssueDetails>(`/issues/${encodeURIComponent(id)}`)),
};
