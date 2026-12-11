import { AR_PATTERNS, AR_TEXT } from './ar';

export type Lang = 'en' | 'ar';

const norm = (s: string) => s.replace(/\s+/g, ' ').trim();

/** Arabic text for an English UI string, or the same string when no translation exists. */
export function translate(source: string): string {
  const key = norm(source);
  if (!key) return source;
  let out: string | undefined = AR_TEXT[key];
  if (out === undefined && key.toLowerCase().startsWith('no search provider is configured')) {
    out = 'تعذر البحث في السوق لعدم إعداد مزود بحث. لم تُجرَ عملية بحث ولم تُنشأ ادعاءات غير موثقة.';
  }
  if (out === undefined) {
    for (const [re, fn] of AR_PATTERNS) {
      const m = key.match(re);
      if (m) { out = fn(...m.slice(1)); break; }
    }
  }
  if (out === undefined) return source;
  const lead = source.match(/^\s*/)?.[0] ?? '';
  const trail = source.match(/\s*$/)?.[0] ?? '';
  return lead + out + trail;
}

const ATTRS = ['placeholder', 'aria-label', 'title', 'alt'];
const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'CODE', 'PRE', 'TEXTAREA']);
const skip = (el: Element | null) => !!el && (SKIP.has(el.tagName) || !!el.closest('[translate="no"]'));

interface Rec { orig: string; tr: string }
const texts = new Map<Text, Rec>();
const attrs = new Map<Element, Record<string, Rec>>();
let lang: Lang = 'en';
let observer: MutationObserver | null = null;

function doText(n: Text) {
  if (skip(n.parentElement)) return;
  const rec = texts.get(n);
  if (rec && n.nodeValue === rec.tr) return;
  if (lang === 'en') { texts.delete(n); return; }
  const orig = n.nodeValue ?? '';
  const tr = translate(orig);
  if (tr !== orig) { texts.set(n, { orig, tr }); n.nodeValue = tr; } else texts.delete(n);
}

function doAttrs(el: Element) {
  if (skip(el)) return;
  for (const a of ATTRS) {
    const v = el.getAttribute(a);
    if (v === null) continue;
    const map = attrs.get(el)?.[a];
    if (map && v === map.tr) continue;
    if (lang === 'en') continue;
    const tr = translate(v);
    if (tr !== v) { const m = attrs.get(el) ?? {}; m[a] = { orig: v, tr }; attrs.set(el, m); el.setAttribute(a, tr); }
  }
}

function walk(root: Node) {
  if (root.nodeType === Node.TEXT_NODE) { doText(root as Text); return; }
  if (root.nodeType !== Node.ELEMENT_NODE) return;
  const el = root as Element;
  doAttrs(el);
  const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  let n = w.nextNode();
  while (n) { if (n.nodeType === Node.TEXT_NODE) doText(n as Text); else doAttrs(n as Element); n = w.nextNode(); }
}

function restore() {
  texts.forEach((r, n) => { if (n.isConnected && n.nodeValue === r.tr) n.nodeValue = r.orig; });
  attrs.forEach((m, el) => { if (el.isConnected) for (const [a, r] of Object.entries(m)) if (el.getAttribute(a) === r.tr) el.setAttribute(a, r.orig); });
  texts.clear(); attrs.clear();
}

export function startTranslator(next: Lang) {
  observer?.disconnect();
  if (next === 'en' && lang === 'ar') restore();
  lang = next;
  document.documentElement.lang = next;
  document.documentElement.dir = next === 'ar' ? 'rtl' : 'ltr';
  if (next === 'en') { observer = null; return; }
  walk(document.body);
  document.title = translate(document.title);
  observer = new MutationObserver((records) => {
    observer?.disconnect();
    for (const r of records) {
      if (r.type === 'childList') r.addedNodes.forEach(walk);
      else if (r.type === 'characterData') doText(r.target as Text);
      else if (r.type === 'attributes') doAttrs(r.target as Element);
    }
    observer?.observe(document.body, OPTS);
  });
  observer.observe(document.body, OPTS);
}
const OPTS: MutationObserverInit = { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS };
