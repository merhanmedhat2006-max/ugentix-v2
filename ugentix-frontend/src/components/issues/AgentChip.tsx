import { AgentIdentity } from '../agents/AgentIdentity';
import { getAgentById } from '../../config/agentDetails';

/** Related agent with the supplied character image. Falls back to text for an unknown agent_id. */
export function RelatedAgent({ agentId, size = 'sm' }: { agentId?: string; size?: 'sm' | 'md' }) {
  if (!agentId) return <span>None</span>;
  const a = getAgentById(agentId);
  if (!a) return <span>{agentId}</span>;
  return <AgentIdentity image={a.image} name={a.name} role={a.role} color={a.color} size={size} />;
}
