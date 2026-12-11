import { useLanguage } from '../../i18n/LanguageContext';
import { Icon } from '../../icons';

/** Switches the whole website between English and Arabic. Shows the language you can switch to. */
export function LanguageSwitcher({ className = '' }: { className?: string }) {
  const { language, setLanguage } = useLanguage();
  const next = language === 'ar' ? 'en' : 'ar';
  return (
    <button type="button" className={`lang-switch ${className}`} onClick={() => setLanguage(next)} lang={next} aria-label={next === 'ar' ? 'Switch language to Arabic' : 'Switch language to English'} translate="no">
      <Icon name="globe" size={18} />
      <span>{next === 'ar' ? 'العربية' : 'English'}</span>
    </button>
  );
}
