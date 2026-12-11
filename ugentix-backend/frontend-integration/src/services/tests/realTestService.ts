import { api } from '../http';
import { call } from '../errors';
import type { TestSubmissionResult } from '../../types/test';
import type { TestService } from './testService';

export const realTestService: TestService = {
  mode: 'real',
  submitTestConfiguration: (request) => call(() => api<TestSubmissionResult>('/tests', { method: 'POST', body: request })),
};
