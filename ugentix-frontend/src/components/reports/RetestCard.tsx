import { useState } from 'react';
import { Alert, Badge, Button, Card } from '../ui';
import { api } from '../../services/http';

/** What the runner stored when this run repeated an earlier one. Absent until a re-test has finished. */
export interface RetestBlock {
  previous_label: string;
  current_label: string;
  pages_rechecked: number;
  summary: { fixed: number; unresolved: number; new: number; unverified: number; previous_total: number; current_total: number };
  fixed: RetestRow[];
  unresolved: RetestRow[];
  new: RetestRow[];
  unverified: RetestRow[];
  method: string;
}

export interface RetestRow {
  status: string;
  code: string;
  issue_type: string;
  severity: string;
  page_url: string;
  description: string;
  issue_id?: string;
  previous_issue_id?: string;
}

const TONE: Record<string, 'success' | 'danger' | 'warning' | 'neutral'> = {
  fixed: 'success',
  unresolved: 'danger',
  new: 'warning',
  unverified: 'neutral',
};

/**
 * Re-test and compare: runs the same configuration again and shows what the newer run found.
 * The counts come from the two stored runs, not from a fresh judgement: a finding whose page the newer run
 * never loaded is shown as unverified, never as fixed.
 */
export function RetestCard({ simulationId, retest, ar = false }: { simulationId: string; retest?: RetestBlock | null; ar?: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function start() {
    setBusy(true);
    setError(null);
    try {
      const result = await api<{ simulation_id: string }>(`/simulations/${encodeURIComponent(simulationId)}/retest`, { method: 'POST' });
      window.location.assign(`/simulations/${encodeURIComponent(result.simulation_id)}/live`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The re-test could not be started.');
      setBusy(false);
    }
  }

  const buckets: [keyof RetestBlock, string, string][] = [
    ['fixed', 'Fixed', 'اتصلحت'],
    ['unresolved', 'Still present', 'لسه موجودة'],
    ['new', 'New', 'جديدة'],
    ['unverified', 'Unverified', 'غير متحقق منها'],
  ];

  return (
    <Card title={ar ? 'إعادة الاختبار والمقارنة' : 'Re-test and compare'}>
      {!retest ? (
        <>
          <p style={{ marginTop: 0 }}>
            {ar
              ? 'تشغيل نفس الاختبار تاني على نفس المنتج ومقارنة النتائج بالجولة دي. الجولة القديمة بتتحفظ زي ما هي.'
              : 'Run the same test again against the same product and compare the two runs. The earlier run is kept as it is.'}
          </p>
          {error && <Alert tone="error">{error}</Alert>}
          <Button onClick={start} loading={busy} disabled={busy}>{ar ? 'شغّل نفس الاختبار تاني' : 'Run the same test again'}</Button>
        </>
      ) : (
        <>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
            {buckets.map(([key, en, arabic]) => (
              <Badge key={key} tone={TONE[key]}>{ar ? arabic : en}: {retest.summary[key as keyof typeof retest.summary] as number}</Badge>
            ))}
          </div>
          <p className="settings-note" style={{ marginTop: 0 }}>
            {ar
              ? `اتفحص ${retest.pages_rechecked} صفحة تاني. المقارنة بتطابق كل مشكلة بكودها وصفحتها.`
              : `${retest.pages_rechecked} page(s) were loaded again. Findings are matched by defect code and page.`}
          </p>
          {(['fixed', 'unresolved', 'new', 'unverified'] as const).map((key) => (
            retest[key].length > 0 && (
              <details key={key} className="ux-details" open={key === 'unresolved'}>
                <summary>{ar ? buckets.find((b) => b[0] === key)?.[2] : buckets.find((b) => b[0] === key)?.[1]} ({retest[key].length})</summary>
                <ul className="plain-list">
                  {retest[key].map((row) => (
                    <li key={`${row.code}-${row.page_url}-${row.issue_id ?? row.previous_issue_id}`}>
                      {row.issue_id ? <a className="link" href={`/issues/${encodeURIComponent(row.issue_id)}`}>{row.code}</a> : row.code}
                      {' '}<span className="settings-note">{row.page_url}</span>
                    </li>
                  ))}
                </ul>
              </details>
            )
          ))}
          <p className="settings-note" style={{ marginBottom: 0 }}>
            {ar
              ? 'ده مقارنة بين جولتين، مش قياس لتحسن التسويق.'
              : 'This compares two runs. It does not measure marketing performance.'}
          </p>
          {error && <Alert tone="error">{error}</Alert>}
          <Button onClick={start} loading={busy} disabled={busy} variant="secondary">{ar ? 'إعادة الاختبار مرة تانية' : 'Re-test again'}</Button>
        </>
      )}
    </Card>
  );
}
