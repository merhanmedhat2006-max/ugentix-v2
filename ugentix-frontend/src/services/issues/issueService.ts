import type { IssueDetails, IssueListItem } from '../../types/report';

export interface IssueService {
  readonly mode: 'mock' | 'real';
  listIssues(): Promise<IssueListItem[]>;
  getIssue(issue_id: string): Promise<IssueDetails>;
}
