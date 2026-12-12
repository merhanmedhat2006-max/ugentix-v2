import { Badge, Card } from '../ui';

/**
 * The report index: the twelve sections the specification asks for, each pointing at the part of this page that
 * answers it. A section with no data for this run says so instead of linking to an empty box.
 */
export interface SectionIndexProps {
  ar?: boolean;
  findings: number;
  hasGraph: boolean;
  hasSimulation: boolean;
  marketStatus?: string;
  strategyStatus?: string;
  hasPlan: boolean;
  hasRetest: boolean;
  health?: number | null;
}

export function SectionIndex({ ar = false, findings, hasGraph, hasSimulation, marketStatus, strategyStatus, hasPlan, hasRetest, health }: SectionIndexProps) {
  const rows: { key: string; href: string; en: string; arabic: string; ok: boolean; note?: string }[] = [
    { key: 'overview', href: '#sec-overview', en: 'Product overview', arabic: 'نظرة عامة على المنتج', ok: true },
    { key: 'health', href: '#sec-overview', en: 'Product health', arabic: 'صحة المنتج', ok: typeof health === 'number', note: typeof health === 'number' ? `${health} / 100` : undefined },
    { key: 'issues', href: '#sec-findings', en: 'Issues and evidence', arabic: 'المشكلات والأدلة', ok: findings > 0, note: `${findings}` },
    { key: 'simulation', href: '#sec-simulation', en: 'User simulation', arabic: 'محاكاة المستخدمين', ok: hasSimulation },
    { key: 'coverage', href: '#sec-coverage', en: 'Behaviour graph and coverage', arabic: 'رسم السلوك والتغطية', ok: hasGraph },
    { key: 'market', href: '#sec-intelligence', en: 'Market intelligence', arabic: 'معلومات السوق', ok: marketStatus === 'ok' || marketStatus === 'partial' },
    { key: 'customers', href: '#sec-intelligence', en: 'Ideal customer profile', arabic: 'العميل المثالي', ok: !!strategyStatus },
    { key: 'marketing', href: '#sec-intelligence', en: 'Marketing strategy', arabic: 'خطة التسويق', ok: strategyStatus === 'computed' || strategyStatus === 'partial' },
    { key: 'plan', href: '#sec-intelligence', en: 'Optimisation plan and roadmap', arabic: 'خطة التحسين وخريطة الطريق', ok: hasPlan },
    { key: 'retest', href: '#sec-retest', en: 'Re-test and compare', arabic: 'إعادة الاختبار والمقارنة', ok: hasRetest },
  ];

  return (
    <Card title={ar ? 'أقسام التقرير' : 'Report sections'}>
      <p className="settings-note" style={{ marginTop: 0 }}>
        {ar
          ? 'كل قسم هنا بيوصل للجزء اللي بيجاوب عليه في الصفحة دي. القسم اللي مالوش بيانات في الجولة دي بيقول كده.'
          : 'Each section links to the part of this page that answers it. A section with no data for this run says so.'}
      </p>
      <ul className="plain-list">
        {rows.map((row) => (
          <li key={row.key}>
            {row.ok ? <a className="link" href={row.href}>{ar ? row.arabic : row.en}</a> : <span>{ar ? row.arabic : row.en}</span>}
            {' '}
            {row.ok
              ? (row.note ? <Badge tone="neutral">{row.note}</Badge> : null)
              : <Badge tone="warning">{ar ? 'غير متاح في الجولة دي' : 'not available for this run'}</Badge>}
          </li>
        ))}
      </ul>
    </Card>
  );
}
