import { useMemo, useState } from 'react';
import { Badge, EmptyState, Tabs, type TabItem } from '../ui';
import { RunStatusBadge } from '../simulations/parts';
import { SeverityBadge } from '../applications/StatusBadges';
import { getAgentById } from '../../config/agentDetails';
import { formatDateTime } from '../../lib/format';
import type { DetectedIssue } from '../../types/application';
import type { AgentFeedbackMessage, AgentRunStatus } from '../../types/simulation';
import './feedback.css';

interface Props {
  messages: AgentFeedbackMessage[];
  /** agent_id values in this simulation, in display order. */
  agentIds: string[];
  statusByAgent: Record<string, AgentRunStatus>;
  issues: DetectedIssue[];
}

/** Chat-style feedback. Each agent has its own image, name, role, status, color and bubbles. */
export function AgentFeedbackChat({ messages, agentIds, statusByAgent, issues }: Props) {
  const [filter, setFilter] = useState('all');
  const agents = agentIds.map((id) => getAgentById(id)).filter((a): a is NonNullable<typeof a> => Boolean(a));
  const visible = useMemo(() => messages.filter((m) => filter === 'all' || m.agent_id === filter), [messages, filter]);
  const idOf = (type: string) => agentIds.find((id) => getAgentById(id)?.agent_type === type) ?? type;

  const tabs: TabItem[] = [
    { id: 'all', label: <>All Agents <Badge>{messages.length}</Badge></> },
    ...agents.map((a) => {
      const id = idOf(a.agent_type);
      return {
        id, color: a.color,
        label: <><img className="chat-tab__img" src={a.image} alt="" />{a.name} <Badge>{messages.filter((m) => m.agent_id === id).length}</Badge></>,
      };
    }),
  ];
  const current = agents.find((a) => idOf(a.agent_type) === filter);

  return (
    <div className="chat">
      <Tabs label="Filter feedback by agent" idPrefix="feedback" tabs={tabs} active={filter} onChange={setFilter} />
      <div id="feedback-panel" role="tabpanel" aria-labelledby={`feedback-tab-${filter}`} className="chat__panel">
        {current && (
          <div className="chat__agent-header" style={{ background: current.color }}>
            <span className="chat__avatar chat__avatar--lg"><img src={current.image} alt={`${current.name} character`} /></span>
            <div>
              <strong>{current.name}</strong>
              <div className="chat__role">{current.role}</div>
              <RunStatusBadge status={statusByAgent[filter] ?? 'waiting'} />
            </div>
          </div>
        )}
        {visible.length === 0 ? (
          <EmptyState title="No feedback yet" description={messages.length === 0 ? 'Agent feedback appears here once a simulation has run.' : 'This agent has no feedback in this simulation.'} />
        ) : (
          <ol className="chat__list" aria-label="Agent feedback messages">
            {visible.map((m) => {
              const a = getAgentById(m.agent_id);
              if (!a) return null;
              const related = (m.related_issue_ids ?? []).map((id) => issues.find((i) => i.issue_id === id)).filter((i): i is DetectedIssue => Boolean(i));
              return (
                <li key={m.feedback_id} className="chat__msg">
                  <span className="chat__avatar" style={{ background: a.color }}><img src={a.image} alt={`${a.name} character`} loading="lazy" /></span>
                  <div className="chat__bubble" style={{ background: a.color }}>
                    <div className="chat__meta">
                      <strong>{a.name}</strong>
                      <span className="chat__role">{a.role}</span>
                      <RunStatusBadge status={statusByAgent[m.agent_id] ?? 'waiting'} />
                      {m.timestamp && <time className="chat__time" dateTime={m.timestamp}>{formatDateTime(m.timestamp)}</time>}
                    </div>
                    <p className="chat__text">{m.feedback_description}</p>
                    <p className="chat__type">Type: {m.feedback_type.replace(/_/g, ' ')}</p>
                    {related.length > 0 && (
                      <ul className="chat__related" aria-label="Related issues">
                        {related.map((i) => (
                          <li key={i.issue_id}><SeverityBadge severity={i.severity} /> {i.description}<span className="chat__url">{i.page_url}</span></li>
                        ))}
                      </ul>
                    )}
                    {m.recommendation && <p className="chat__rec"><strong>Recommendation:</strong> {m.recommendation}</p>}
                  </div>
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </div>
  );
}
