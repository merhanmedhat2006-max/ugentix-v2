import type {
  LiveCapabilities, LiveSnapshot, SimulationDetails, SimulationListItem,
} from '../../types/simulation';

export interface SimulationService {
  readonly mode: 'mock' | 'real';
  listSimulations(): Promise<SimulationListItem[]>;
  getSimulation(simulation_id: string): Promise<SimulationDetails>;
}

export type LiveListener = (event: { snapshot?: LiveSnapshot; error?: string }) => void;

/**
 * Live monitoring contract. A real implementation would push updates from a backend.
 * No connection address is defined anywhere in this project: none is known, so none is guessed.
 */
export interface SimulationLiveService {
  readonly mode: 'mock' | 'real';
  readonly capabilities: LiveCapabilities;
  /** Starts listening. Returns a function that stops listening. */
  subscribe(simulation_id: string, listener: LiveListener): () => void;
  stopSimulation(simulation_id: string): Promise<void>;
}
