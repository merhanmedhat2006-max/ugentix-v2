import { realTestService } from './realTestService';
import type { TestService } from './testService';

/** The UI always talks to the backend: there is no mock service in this build. */
export const testService: TestService = realTestService;
