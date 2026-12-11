/**
 * Arabic for the reasoning layer, composed from the numbers the engine sends.
 *
 * Each function takes the structured payload and returns a sentence, or an empty string when the payload carries no
 * value this language can state. Nothing here falls back to English: a sentence that cannot be said is left out.
 */
import { CONFIG_AR } from './ar';

type Basis = Record<string, unknown> | undefined | null;
const num = (v: unknown, digits = 2): string => {
  const n = Number(v);
  if (!Number.isFinite(n)) return '';
  return Number.isInteger(n) ? String(n) : n.toFixed(digits);
};
const stateAr = (s: unknown): string =>
  s === 'untested' ? 'لم تُختبر' : s === 'broken' ? 'معطوبة' : s === 'ok' ? 'سليمة' : '';

/** One claim from the graph read, with the number it rests on. Empty when the metric is unknown. */
export function arGraphClaim(basis: Basis): string {
  if (!basis) return '';
  const metric = String(basis.metric ?? '');
  const label = String(basis.label ?? '');
  if (metric === 'pagerank') {
    return `يتركّز الزوار على "${label}": فهي الأعلى في ترتيب الصفحات (${num(basis.value, 3)}) بين ${num(basis.nodes)} عقدة.`;
  }
  if (metric === 'articulation_points') {
    return `${num(basis.count)} صفحة تحمل الموقع معًا: فقدان إحداها يفصل الباقي.`;
  }
  if (metric === 'bridges') {
    return `${num(basis.count)} رابط تنقّل هو المسار الوحيد بين جزأين من الموقع، وانكساره يترك الزوار عالقين.`;
  }
  if (metric === 'risk_aware_priority') {
    const f = (basis.factors ?? {}) as Record<string, unknown>;
    const state = stateAr(f.state);
    return `الصفحة الأولى بالإصلاح هي "${label}": ${num(f.risk)} نقطة أدلة أعطال، ومركزية ${num(f.centrality)}${state ? `، والحالة ${state}` : ''}.`;
  }
  return '';
}

/** What a claim rests on, in words instead of a JSON blob. */
export function arBasis(basis: Basis): string {
  if (!basis) return '';
  const metric = String(basis.metric ?? '');
  if (metric === 'pagerank') return `الأساس: ترتيب الصفحات ${num(basis.value, 3)} عبر ${num(basis.nodes)} عقدة`;
  if (metric === 'articulation_points') return `الأساس: عدد نقاط القطع ${num(basis.count)}`;
  if (metric === 'bridges') return `الأساس: عدد الجسور ${num(basis.count)}`;
  if (metric === 'risk_aware_priority') {
    const f = (basis.factors ?? {}) as Record<string, unknown>;
    const state = stateAr(f.state);
    return `الأساس: أدلة الأعطال ${num(f.risk)} · المركزية ${num(f.centrality)} · الحداثة ${num(f.novelty)}${state ? ` · الحالة ${state}` : ''}`;
  }
  return '';
}

/** Why the market layer did or did not move the plan, from the counts it measured. */
export function arMarketReason(effect: Record<string, unknown> | undefined | null): string {
  if (!effect) return '';
  const terms = Number(effect.terms_used ?? 0);
  const touched = Number(effect.findings_touched ?? 0);
  if (!terms) return 'لم تُستخرج كلمات سوق من الأدلة، فبقيت الخطة كما هي بدونها.';
  if (!touched) return 'كلمات السوق لا تظهر في أي عطل وجدته الجولة، فلم تُرجّح أي إصلاح.';
  if (effect.changed_selection) return `كلمات السوق لمست ${touched} عطلًا وغيّرت الإصلاحات المختارة.`;
  if (effect.changed_order) return `كلمات السوق لمست ${touched} عطلًا وغيّرت ترتيب الإصلاحات.`;
  return `كلمات السوق لمست ${touched} عطلًا، لكن الإصلاحات نفسها تفوز معها وبدونها.`;
}

/** Why no customer group is claimed, from the voice counts of the sources actually read. */
export function arNoSegment(market: Record<string, any>): string {
  const sources = Number(market?.evidence?.length ?? 0);
  const voice = market?.voice ?? {};
  const customer = Number(voice.customer ?? 0);
  const competitor = Number(voice.competitor ?? 0);
  const vendor = Number(voice.vendor ?? 0);
  if (!customer) {
    return `لا يُقرأ أي من ${sources} مصدرًا ككلام مشترٍ: ${competitor} منها تتحدث عن منافسين أو منتجات، و${vendor} صفحات بائعين، لذلك لا نُعلن أي مجموعة عملاء.`;
  }
  return `${customer} من ${sources} مصدرًا فقط تُقرأ ككلام مشترٍ، ولم تبلغ أي مجموعة الحد الأدنى، لذلك لا نُعلن أي مجموعة عملاء.`;
}

/** How many sources, in the reader's language. */
export function arSources(n: number): string {
  return `${n} مصدر`;
}

/** The name of a comparison configuration. */
export function arConfig(name: string): string {
  return CONFIG_AR[name] ?? name.replace(/_/g, ' ');
}

/** The Arabic description of each comparison configuration. */
export function arConfigDescription(name: string): string {
  if (name === 'detector_only') return 'نتائج الجولة مرتبة بالخطورة، بلا استدلال من الرسم وبلا أدلة سوق';
  if (name === 'graph_guided') return 'النتائج نفسها، مرتبة ومخطط لها بالرسم السلوكي وحلّال دقيق ضمن الميزانية';
  if (name === 'full_market') return 'خطة بإرشاد الرسم، وتضيف مجموعات السوق وزنًا للإصلاحات التي تمسّها كلماتها';
  return '';
}

/** What the visitor did in one step, from the kind of action the engine recorded. */
export function arStep(kind: string): string {
  const map: Record<string, string> = {
    navigation: 'فتح صفحة',
    goto: 'فتح صفحة',
    click: 'نقر',
    type: 'كتابة في حقل',
    fill: 'كتابة في حقل',
    scroll: 'تمرير',
    hover: 'تمرير المؤشر',
    wait: 'انتظار',
    back: 'رجوع',
    submit: 'إرسال نموذج',
    keyboard: 'استخدام لوحة المفاتيح',
  };
  return map[kind] ?? 'خطوة مسجّلة';
}

/** The Arabic sentence for an engine finding, from its code; the stored text when there is no code. */
export function arFinding(code: string | undefined, params: Record<string, unknown> | undefined, arabic: boolean, fallback: string, sentence: (c: string, p: Record<string, unknown> | undefined, a: boolean, f: string) => string): string {
  if (arabic && code) return sentence(code, params, true, '');
  return fallback;
}
