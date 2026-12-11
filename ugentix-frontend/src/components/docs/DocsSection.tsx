import { Badge } from '../ui';
import { Icon } from '../../icons';
import type { DocBlock, DocSection } from '../../config/docs';
import './docs.css';

function Block({ block }: { block: DocBlock }) {
  switch (block.type) {
    case 'p': return <p>{block.text}</p>;
    case 'ul': return <ul>{block.items.map((i) => <li key={i}>{i}</li>)}</ul>;
    case 'code': return <pre className="docs-code" tabIndex={0}><code>{block.text}</code></pre>;
    case 'note':
      return (
        <div className={`docs-note docs-note--${block.tone}`} role="note">
          <Icon name={block.tone === 'planned' ? 'clock' : 'info'} size={18} />
          <p>{block.text}</p>
        </div>
      );
    case 'table':
      return (
        <div className="docs-table-wrap" role="region" aria-label="Table" tabIndex={0}>
          <table className="docs-table">
            <thead><tr>{block.head.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
            <tbody>{block.rows.map((r) => <tr key={r[0]}>{r.map((c, i) => (i === 0 ? <th key={c} scope="row">{c}</th> : <td key={c}>{c}</td>))}</tr>)}</tbody>
          </table>
        </div>
      );
  }
}

/** One documentation section with an anchor id, title, optional status badge and content blocks. */
export function DocsSectionView({ section }: { section: DocSection }) {
  return (
    <section id={section.id} className="docs-section" aria-labelledby={`${section.id}-title`}>
      <div className="docs-section__head">
        <h2 id={`${section.id}-title`}>{section.title}</h2>
        {section.status && <Badge tone="warning">{section.status === 'planned' ? 'Planned' : 'Coming soon'}</Badge>}
      </div>
      {section.blocks.map((b, i) => <Block key={i} block={b} />)}
    </section>
  );
}
