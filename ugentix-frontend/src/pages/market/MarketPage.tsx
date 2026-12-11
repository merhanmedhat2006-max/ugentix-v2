import { useState } from 'react';
import { Alert, Badge, Button, Card, EmptyState, Input, LoadingState, type BadgeTone } from '../../components/ui';
import { useAsyncData } from '../../hooks/useAsyncData';
import { useLanguage } from '../../i18n/LanguageContext';
import { formatDateTime } from '../../lib/format';
import { getServiceErrorMessage } from '../../services/applications';
import { marketService, type MarketResearch } from '../../services/market/marketService';
import '../../components/applications/applications.css';
import './market.css';

const TIER_TONE: Record<string, BadgeTone> = {
  primary: 'success',
  trade: 'info',
  aggregator: 'warning',
  weak: 'danger',
};

/** Lines of the rendered report: headings become headings, everything else stays as written. */
function ReportText({ markdown }: { markdown: string }) {
  return (
    <div className="market-report">
      {markdown.split('\n').map((line, index) => {
        const key = `${index}-${line.slice(0, 12)}`;
        if (/^#{1,3}\s/.test(line)) return <h3 key={key}>{line.replace(/^#{1,3}\s/, '')}</h3>;
        if (!line.trim()) return <div key={key} style={{ height: 8 }} />;
        if (/^[-*]\s/.test(line)) return <p key={key} className="market-report__item">{line.replace(/^[-*]\s/, '')}</p>;
        return <p key={key}>{line}</p>;
      })}
    </div>
  );
}

export function MarketPage() {
  const { language } = useLanguage();
  const ar = language === 'ar';
  const caps = useAsyncData(() => marketService.capabilities(), []);
  const [query, setQuery] = useState('');
  const [product, setProduct] = useState('');
  const [maxSources, setMaxSources] = useState('6');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [report, setReport] = useState<MarketResearch>();
  const [copied, setCopied] = useState(false);

  async function run() {
    if (query.trim().length < 2) { setError('Write what you want to research first.'); return; }
    setBusy(true); setError(undefined); setCopied(false);
    try {
      setReport(await marketService.research({ query: query.trim(), product: product.trim(), max_sources: Number(maxSources) }));
    } catch (e) {
      setError(getServiceErrorMessage(e));
      setReport(undefined);
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    if (!report) return;
    try {
      await navigator.clipboard.writeText(report.markdown);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Market research</h1>
          <p>Ask about a market, a product or a competitor. The search runs, the pages are read, and every claim in the answer carries a number that points at its source.</p>
        </div>
      </div>

      <Card title="What do you want to know?">
        <div style={{ display: 'grid', gap: 'var(--space-4)' }}>
          <Input label="Your question" name="query" placeholder="ecommerce checkout usability statistics 2026"
                 value={query} maxLength={300}
                 onChange={(e) => { setQuery(e.target.value); setError(undefined); }}
                 onKeyDown={(e) => { if (e.key === 'Enter') run(); }} />
          <div className="goal-add">
            <Input label="Product or company (optional)" name="product" placeholder="Checkout audit tool"
                   value={product} maxLength={120} onChange={(e) => setProduct(e.target.value)} />
            <label className="field">
              <span className="field__label">Sources to read</span>
              <select className="input" value={maxSources} onChange={(e) => setMaxSources(e.target.value)}>
                {['4', '6', '8', '10'].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
          </div>
          <div style={{ display: 'flex', gap: 'var(--space-3)', alignItems: 'center', flexWrap: 'wrap' }}>
            <Button onClick={run} loading={busy} disabled={busy} icon="search">Run the research</Button>
            <span className="settings-note" style={{ margin: 0 }}>A run reads real pages and can take a minute.</span>
          </div>
          {error && <Alert tone="error">{error}</Alert>}
        </div>
      </Card>

      {busy && <LoadingState label="Searching, reading the sources and writing the report…" />}

      {!busy && !report && !error && (
        <Card title="How the answer is built">
          {caps.loading && <LoadingState label="Checking which search providers are configured…" />}
          {caps.error != null && <Alert tone="warning">Could not read the provider state. The research still tries the configured providers.</Alert>}
          {caps.data && (
            <pre className="market-capabilities">{caps.data.text}</pre>
          )}
          <p className="settings-note" style={{ marginBottom: 0 }}>
            Sources are ranked: a primary source publishes the data itself, a trade publication reports on it, an aggregator restates it, and a weak page is mostly advertising. The tier of each source is printed with its number.
          </p>
        </Card>
      )}

      {report && (
        <>
          <Card title="The report">
            <div className="page-head__actions" style={{ marginBottom: 'var(--space-3)' }}>
              <Badge tone={report.status === 'ok' ? 'success' : 'warning'}>{report.status}</Badge>
              <span className="settings-note" style={{ margin: 0 }}>{ar
                ? `كُتب في ${formatDateTime(report.generated_at)} من ${report.sources.length} مصدر`
                : `Written ${formatDateTime(report.generated_at)} from ${report.sources.length} source(s)`}</span>
              <Button variant="secondary" size="sm" onClick={copy}>{copied ? 'Copied' : 'Copy the report'}</Button>
            </div>
            {report.notes.length > 0 && report.notes.map((note) => <Alert key={note} tone="info">{note}</Alert>)}
            <ReportText markdown={report.markdown} />
          </Card>

          <Card title={ar ? `المصادر (${report.sources.length})` : `Sources (${report.sources.length})`}>
            {report.sources.length === 0 ? (
              <EmptyState title="No source could be read" description="The search returned nothing this report could use. Try a narrower question." />
            ) : (
              <table className="data-table">
                <thead><tr><th>#</th><th>Source</th><th>Kind of source</th><th>Read</th><th>Evidence</th></tr></thead>
                <tbody>
                  {report.sources.map((source) => (
                    <tr key={source.url}>
                      <td>{source.number}</td>
                      <td style={{ overflowWrap: 'anywhere' }}>
                        <a className="link" href={source.url} target="_blank" rel="noreferrer">{source.url}</a>
                        {source.quality_note && <div className="settings-note" style={{ margin: '2px 0 0' }}>{source.quality_note}</div>}
                      </td>
                      <td>{source.tier_label ? <Badge tone={TIER_TONE[source.tier] ?? 'neutral'}>{source.tier_label}</Badge> : '—'}</td>
                      <td>{source.retrieved_at ? formatDateTime(source.retrieved_at) : '—'}</td>
                      <td>{ar
                        ? `${source.verified} متحقق${source.inferred ? `، ${source.inferred} مستنتج` : ''}`
                        : `${source.verified} verified${source.inferred ? `, ${source.inferred} inferred` : ''}`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
