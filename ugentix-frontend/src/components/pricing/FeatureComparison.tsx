import { Icon } from '../../icons';
import type { ComparisonRow, Plan } from '../../config/pricing';
import './pricing.css';

interface FeatureComparisonProps {
  plans: Plan[];
  rows: ComparisonRow[];
}

/** Feature comparison table. Scrolls horizontally on small screens with a sticky feature column. */
export function FeatureComparison({ plans, rows }: FeatureComparisonProps) {
  return (
    <div className="compare" role="region" aria-label="Plan feature comparison" tabIndex={0}>
      <table className="compare__table">
        <thead>
          <tr>
            <th scope="col">Feature</th>
            {plans.map((p) => <th key={p.id} scope="col">{p.name}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.feature}>
              <th scope="row">{row.feature}</th>
              {plans.map((p) => {
                const v = row.values[p.id];
                return (
                  <td key={p.id}>
                    {v === true ? <><Icon name="check" size={18} aria-label="Included" /></>
                      : v === false ? <Icon name="minus" size={18} aria-label="Not included" className="compare__no" />
                      : <span className={v === 'Planned' ? 'compare__planned' : ''}>{v}</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
