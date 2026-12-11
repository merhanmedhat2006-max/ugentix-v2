import { ServiceError } from '../../types/application';
import { realSimulationLiveService, realSimulationService } from './realSimulationService';
import type { SimulationLiveService, SimulationService } from './simulationService';

/** The UI always talks to the backend: there is no mock service in this build. */
export const simulationService: SimulationService = realSimulationService;
export const simulationLiveService: SimulationLiveService = realSimulationLiveService;
export type { SimulationService, SimulationLiveService };

export const errorText = (e: unknown) => (e instanceof ServiceError ? e.message : 'Something went wrong. Please try again.');
