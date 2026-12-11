import { api } from '../http';
import { call, toServiceError } from '../errors';
import type { LiveSnapshot, SimulationDetails, SimulationListItem } from '../../types/simulation';
import type { LiveListener, SimulationLiveService, SimulationService } from './simulationService';

const enc = encodeURIComponent;
const POLL_MS = 1500;

export const realSimulationService: SimulationService = {
  mode: 'real',
  listSimulations: () => call(() => api<SimulationListItem[]>('/simulations')),
  getSimulation: (id) => call(() => api<SimulationDetails>(`/simulations/${enc(id)}`)),
};

/** Live monitoring by polling /simulations/{id}/live until the simulation finishes. */
export const realSimulationLiveService: SimulationLiveService = {
  mode: 'real',
  capabilities: { live_updates: true, stop_simulation: true },

  subscribe(simulation_id: string, listener: LiveListener) {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const tick = async () => {
      try {
        const snapshot = await api<LiveSnapshot>(`/simulations/${enc(simulation_id)}/live`);
        if (!active) return;
        listener({ snapshot });
        if (snapshot.simulation_status === 'queued' || snapshot.simulation_status === 'running') timer = setTimeout(tick, POLL_MS);
      } catch (e) {
        if (active) listener({ error: toServiceError(e).message });
      }
    };
    void tick();
    return () => { active = false; if (timer) clearTimeout(timer); };
  },

  async stopSimulation(simulation_id) {
    await call(() => api<unknown>(`/simulations/${enc(simulation_id)}/stop`, { method: 'POST' }));
  },
};
