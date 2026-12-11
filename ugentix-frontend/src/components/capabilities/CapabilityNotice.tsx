import { Alert } from '../ui';
import { useAsyncData } from '../../hooks/useAsyncData';
import { useLanguage } from '../../i18n/LanguageContext';
import { capabilityService } from '../../services/capabilities';

/**
 * What this machine is missing, said before a test is offered.
 *
 * There is one engine and it drives a real browser, so without the browser a test cannot run at all. The notice names
 * what is missing and the two commands that fix it; it never offers a weaker run in its place.
 */
export function CapabilityNotice({ compact = false }: { compact?: boolean }) {
  const { language } = useLanguage();
  const ar = language === 'ar';
  const { data } = useAsyncData(() => capabilityService.get(), []);
  if (!data || data.browser.available) return null;
  const commands = data.browser.install_commands ?? [];
  return (
    <Alert tone="warning">
      <p style={{ margin: 0, fontWeight: 600 }}>
        {ar
          ? 'الاختبار لا يعمل على هذا الجهاز: لا يوجد متصفح.'
          : 'Tests cannot run on this machine: no browser is installed.'}
      </p>
      {!compact && data.browser.reason && (
        <p style={{ margin: '6px 0 0' }} className="settings-note">
          {ar ? (data.browser.reason_ar || data.browser.reason) : data.browser.reason}
        </p>
      )}
      <p style={{ margin: '6px 0 0' }}>
        {ar ? 'ثبّت المتصفح بأمرين: ' : 'Install the browser with two commands: '}
        {commands.map((cmd, i) => (
          <span key={cmd}>
            {i > 0 && (ar ? ' ثم ' : ' then ')}
            <code>{cmd}</code>
          </span>
        ))}
        {ar ? '، وبعدها أعيدي تشغيل الخادم.' : ', then restart the server.'}
      </p>
      <p style={{ margin: '6px 0 0' }} className="settings-note">
        {ar
          ? 'لا يوجد وضع بديل: الاختبار يعمل بمتصفح حقيقي أو لا يعمل.'
          : 'There is no substitute mode: a test drives a real browser, or it does not run.'}
      </p>
    </Alert>
  );
}
