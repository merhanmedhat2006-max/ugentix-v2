import { useEffect, useState } from 'react';
import { engineService, type EngineInfo } from '../../services/engine/engineService';

/** Shows which AI mode the backend will use for the next test (LLM model or rule-based fallback). */
export function AiModeNote() {
  const [info, setInfo] = useState<EngineInfo | null>(null);
  useEffect(() => {
    let alive = true;
    engineService.getInfo().then((i) => { if (alive) setInfo(i); });
    return () => { alive = false; };
  }, []);
  if (!info) return null;
  const llm = info.llm;
  return (
    <p className="settings-note" style={{ marginTop: 0 }}>
      {llm.mode === 'llm'
        ? `AI mode: LLM. Each agent's next step, the issue analysis and the report text come from ${llm.provider} / ${llm.model}.`
        : `AI mode: rule-based. ${llm.reason}`}
    </p>
  );
}
