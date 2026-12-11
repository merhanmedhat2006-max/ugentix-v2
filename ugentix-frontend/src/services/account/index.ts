import { realAccountService } from './realAccountService';
import type { AccountService } from './accountService';

/** The UI always talks to the backend: there is no mock service in this build. */
export const accountService: AccountService = realAccountService;
