import { ServiceError } from '../../types/application';
import { realApplicationService } from './realApplicationService';
import type { ApplicationService } from './applicationService';

/** The UI always talks to the backend: there is no mock service in this build. */
export const applicationService: ApplicationService = realApplicationService;
export type { ApplicationService };

export function getServiceErrorMessage(error: unknown): string {
  if (error instanceof ServiceError) return error.message;
  return 'Something went wrong. Please try again.';
}
