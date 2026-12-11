/**
 * Sentences for engine findings, built from the stable defect code and its parameters.
 *
 * The engine never sends prose to the screen: it sends a code such as "mixed_content" and the values that sentence
 * needs. Both languages are rendered here from the same code, so the Arabic report carries exactly the same
 * information as the English one.
 */
type Params = Record<string, unknown>;

const str = (value: unknown): string => (value === null || value === undefined ? '' : String(value));

/** One sentence per defect code. `p` holds the values the engine measured. */
const EN: Record<string, (p: Params) => string> = {
  mixed_content: (p) =>
    `The browser blocked an insecure file on this page (mixed content), so ${str(p.sample) || 'a script'} never loaded.`,
  failed_requests: (p) => `${str(p.count) || '1'} file(s) failed to load on this page, for example ${str(p.sample)}.`,
  console_errors: (p) => `The page logged ${str(p.count) || '1'} script error(s), for example ${str(p.sample)}.`,
  script_errors: (p) => `The page threw ${str(p.count) || '1'} uncaught script error(s), for example ${str(p.sample)}.`,
  slow_page: (p) => `The page took ${str(p.seconds)} seconds to load; visitors may give up waiting.`,
  dead_end: () => 'This page has no links, so a visitor has no way to continue from here.',
  empty_form_accepted: () => 'A form accepted a submission with every required field empty.',
  poor_404: () => 'The "not found" page gives no way back to the site.',
  control_unresponsive: (p) => `The control "${str(p.name)}" did not react after ${str(p.attempts)} clicks.`,
  form_no_validation: () => 'A form has no required fields, so incomplete submissions would not be stopped.',
  missing_title: () => 'The page has no title, so screen readers and browser tabs cannot describe it.',
  missing_lang: () => 'The page does not declare its language, which confuses screen readers.',
  no_h1: () => 'The page has no main heading, so its structure is unclear.',
  heading_skip: () => 'Heading levels are skipped (for example a level 1 followed by a level 3).',
  zoom_blocked: () => 'The page blocks pinch zoom, which hurts low-vision visitors.',
  images_missing_alt: (p) => `${str(p.count) || '1'} image(s) have no text alternative, for example ${str(p.sample)}.`,
  inputs_unlabeled: (p) => `${str(p.count) || '1'} form field(s) have no accessible label, for example ${str(p.sample)}.`,
  controls_unnamed: (p) => `${str(p.count) || '1'} link(s) or button(s) have no accessible name, for example ${str(p.sample)}.`,
  keyboard_trap: (p) => `Keyboard focus got stuck on ${str(p.element)} and could not move on with the Tab key.`,
  focus_indicator_missing: (p) => `${str(p.count) || '1'} focusable element(s) show no visible focus indicator.`,
  keyboard_focus_missing: () => 'Pressing Tab never moved focus to anything, so the page cannot be used with a keyboard.',
  goal_not_completed: (p) => `A visitor could not finish the goal "${str(p.goal)}" within the step limit.`,
  action_failed_repeatedly: (p) => `The same action failed ${str(p.count)} times in a row: ${str(p.action)}.`,
  control_no_reaction: (p) => `${str(p.action)} gave no visible reaction.`,
  action_failed: (p) => `${str(p.action)} failed (${str(p.reason)}).`,
  link_http_error: (p) => `A link led to a page that could not be reached (HTTP ${str(p.status)}).`,
  server_error: (p) => `The server returned HTTP ${str(p.status)} for this page.`,
  page_not_loaded: (p) => `The page could not be loaded (${str(p.reason)}).`,
  review_note: (p) => str(p.text),
};

const AR: Record<string, (p: Params) => string> = {
  mixed_content: (p) =>
    `حجب المتصفح ملفًا غير آمن على هذه الصفحة (محتوى مختلط)، فلم يُحمّل ${str(p.sample) || 'الملف المطلوب'}.`,
  failed_requests: (p) => `فشل تحميل ${str(p.count) || 'ملف واحد'} على هذه الصفحة، ومنها ${str(p.sample)}.`,
  console_errors: (p) => `سجّلت الصفحة ${str(p.count) || 'خطأ'} في وحدة التحكم، ومنها ${str(p.sample)}.`,
  script_errors: (p) => `أطلقت الصفحة ${str(p.count) || 'خطأ'} برمجيًا غير معالَج، ومنها ${str(p.sample)}.`,
  slow_page: (p) => `استغرقت الصفحة ${str(p.seconds)} ثانية للتحميل، وقد يتوقف الزائر عن الانتظار.`,
  dead_end: () => 'لا تحتوي هذه الصفحة على أي روابط، فلا يجد الزائر طريقًا للمتابعة.',
  empty_form_accepted: () => 'قبل نموذج إرسالًا وكل حقوله المطلوبة فارغة.',
  poor_404: () => 'صفحة "غير موجود" لا تعطي طريقًا للعودة إلى الموقع.',
  control_unresponsive: (p) => `العنصر "${str(p.name)}" لم يتفاعل بعد ${str(p.attempts)} نقرات.`,
  form_no_validation: () => 'النموذج لا يحتوي حقولًا مطلوبة، فلن تُمنع الإرسالات الناقصة.',
  missing_title: () => 'الصفحة بلا عنوان، فلا يستطيع قارئ الشاشة ولا تبويب المتصفح وصفها.',
  missing_lang: () => 'الصفحة لا تُعلن لغتها، وهذا يربك قارئات الشاشة.',
  no_h1: () => 'الصفحة بلا عنوان رئيسي، فبنيتها غير واضحة.',
  heading_skip: () => 'مستويات العناوين متخطّاة (مثل عنوان أول ثم ثالث).',
  zoom_blocked: () => 'الصفحة تمنع التكبير بإصبعين، وهذا يضر ضعاف البصر.',
  images_missing_alt: (p) => `${str(p.count) || 'صورة واحدة'} بلا نص بديل، ومنها ${str(p.sample)}.`,
  inputs_unlabeled: (p) => `${str(p.count) || 'حقل واحد'} في النموذج بلا تسمية مقروءة، ومنها ${str(p.sample)}.`,
  controls_unnamed: (p) => `${str(p.count) || 'عنصر واحد'} من الروابط أو الأزرار بلا اسم مقروء، ومنها ${str(p.sample)}.`,
  keyboard_trap: (p) => `علق مؤشر لوحة المفاتيح على ${str(p.element)} ولم ينتقل بمفتاح Tab.`,
  focus_indicator_missing: (p) => `${str(p.count) || 'عنصر واحد'} قابل للتركيز لا يُظهر مؤشر تركيز واضحًا.`,
  keyboard_focus_missing: () => 'مفتاح Tab لم ينقل التركيز إلى أي عنصر، فالصفحة غير قابلة للاستخدام بلوحة المفاتيح.',
  goal_not_completed: (p) => `لم يتمكن زائر من إكمال الهدف "${str(p.goal)}" داخل حد الخطوات.`,
  action_failed_repeatedly: (p) => `فشل الإجراء نفسه ${str(p.count)} مرات متتالية: ${str(p.action)}.`,
  control_no_reaction: (p) => `${str(p.action)} لم يُظهر أي تفاعل مرئي.`,
  action_failed: (p) => `${str(p.action)} فشل (${str(p.reason)}).`,
  link_http_error: (p) => `قاد رابط إلى صفحة تعذّر الوصول إليها (HTTP ${str(p.status)}).`,
  server_error: (p) => `أعاد الخادم HTTP ${str(p.status)} لهذه الصفحة.`,
  page_not_loaded: (p) => `تعذّر تحميل الصفحة (${str(p.reason)}).`,
  review_note: (p) => str(p.text),
};

/** The sentence for a finding, in the requested language. Falls back to the engine's English text. */
export function findingSentence(code: string, params: Params | undefined, arabic: boolean, fallback = ''): string {
  const table = arabic ? AR : EN;
  const build = table[code] ?? EN[code];
  if (!build) return arabic ? fallback && '' : fallback; // unknown code: never print English into an Arabic page
  return build(params ?? {});
}

/** The plan's item as a sentence rather than an internal category name. */
const PLAN: Record<string, [string, string]> = {
  functional: ['Fix the broken behaviour ({n})', 'أصلح السلوك المعطّل ({n})'],
  accessibility: ['Remove the accessibility barriers ({n})', 'أزل عوائق إمكانية الوصول ({n})'],
  incomplete_goal: ['Let visitors finish the journeys they start ({n})', 'اجعل الزائر يكمل ما يبدأه ({n})'],
  navigation: ['Give visitors a way forward ({n})', 'امنح الزائر طريقًا للمتابعة ({n})'],
  usability: ['Make the main action easier to find ({n})', 'اجعل الإجراء الأساسي أسهل في العثور عليه ({n})'],
  performance: ['Make the pages load faster ({n})', 'اجعل الصفحات أسرع تحميلًا ({n})'],
  missing_label: ['Label the fields and images ({n})', 'سمِّ الحقول والصور ({n})'],
  keyboard_trap: ['Let the keyboard move freely ({n})', 'دع لوحة المفاتيح تتحرك بحرية ({n})'],
  broken_link: ['Fix the links that lead nowhere ({n})', 'أصلح الروابط التي لا تؤدي إلى شيء ({n})'],
  repeated_failure: ['Stop the actions that fail twice ({n})', 'أوقف الإجراءات التي تفشل مرتين ({n})'],
};

export function planTitle(id: string, count: number, arabic: boolean): string {
  const type = id.replace(/^fix-/, '');
  const entry = PLAN[type];
  const template = entry ? entry[arabic ? 1 : 0] : arabic ? 'إصلاح: {n}' : 'Fix: {n}';
  return template.replace('{n}', String(count));
}

/** A short name for each defect code, so a plan never shows the engine's token. */
const CODE_TITLES: Record<string, [string, string]> = {
  mixed_content: ['Load the insecure files over HTTPS', 'حمّل الملفات غير الآمنة عبر HTTPS'],
  failed_requests: ['Fix the files that fail to load', 'أصلح الملفات التي يفشل تحميلها'],
  console_errors: ['Fix the script errors on the page', 'أصلح أخطاء السكربت في الصفحة'],
  script_errors: ['Fix the uncaught script errors', 'أصلح الأخطاء البرمجية غير المعالجة'],
  slow_page: ['Make the page load faster', 'اجعل الصفحة أسرع'],
  dead_end: ['Give the page a way onward', 'أضف طريقًا للمتابعة من الصفحة'],
  empty_form_accepted: ['Stop empty forms from being sent', 'امنع إرسال النماذج الفارغة'],
  poor_404: ['Give the not-found page a way back', 'أضف طريق عودة لصفحة "غير موجود"'],
  control_unresponsive: ['Make the control respond when clicked', 'اجعل الزر يستجيب للنقر'],
  form_no_validation: ['Require the fields a form needs', 'اجعل حقول النموذج مطلوبة'],
  missing_title: ['Give the page a title', 'أضف عنوانًا للصفحة'],
  missing_lang: ['Declare the page language', 'حدّد لغة الصفحة'],
  no_h1: ['Give the page one main heading', 'اجعل للصفحة عنوانًا رئيسيًا واحدًا'],
  heading_skip: ['Fix the heading order', 'صحّح ترتيب العناوين'],
  zoom_blocked: ['Allow pinch zoom', 'اسمح بالتكبير باللمس'],
  images_missing_alt: ['Describe the images in words', 'أضف وصفًا نصيًا للصور'],
  inputs_unlabeled: ['Label the form fields', 'أضف تسميات لحقول النموذج'],
  controls_unnamed: ['Name the links and buttons', 'أضف أسماء للروابط والأزرار'],
  keyboard_trap: ['Free the keyboard focus', 'أطلق حبس لوحة المفاتيح'],
  focus_indicator_missing: ['Show where the keyboard focus is', 'أظهر موضع التركيز'],
  keyboard_focus_missing: ['Make the page usable with a keyboard', 'اجعل الصفحة قابلة للاستخدام بلوحة المفاتيح'],
  goal_not_completed: ['Let the visitor finish the goal', 'مكّن الزائر من إكمال الهدف'],
  action_failed_repeatedly: ['Fix the action that keeps failing', 'أصلح الإجراء الذي يفشل دائمًا'],
  control_no_reaction: ['Make the action show a result', 'اجعل الإجراء يُظهر نتيجة'],
  action_failed: ['Fix the action that failed', 'أصلح الإجراء الذي فشل'],
  link_http_error: ['Fix the link that leads nowhere', 'أصلح الرابط الذي لا يؤدي إلى صفحة'],
  page_not_loaded: ['Make the page load', 'اجعل الصفحة تُحمّل'],
  server_error: ['Fix the server error', 'أصلح خطأ الخادم'],
  review_note: ['Read the note left by the run', 'اقرأ الملاحظة التي تركتها الجولة'],
  incomplete_goal: ['Let the visitor finish what they started', 'مكّن الزائر من إتمام ما بدأه'],
};

/** The plan item's name in the reader's language, never the raw engine code. */
export function codeTitle(code: string, arabic: boolean, fallback = ''): string {
  const entry = CODE_TITLES[code];
  if (entry) return entry[arabic ? 1 : 0];
  if (fallback) return fallback;
  return arabic ? 'إصلاح مطلوب' : 'A fix is needed';
}
