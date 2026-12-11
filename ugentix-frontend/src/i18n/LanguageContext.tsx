import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useState, type ReactNode } from 'react';
import { startTranslator, type Lang } from './translator';

interface Ctx { language: Lang; setLanguage: (l: Lang) => void }
const LanguageContext = createContext<Ctx>({ language: 'en', setLanguage: () => undefined });
const KEY = 'ugentix_language';

function initial(): Lang {
  try { const v = window.localStorage.getItem(KEY); if (v === 'ar' || v === 'en') return v; } catch { /* storage unavailable */ }
  return 'en';
}

/** Holds the interface language. Only this preference is stored in the browser (localStorage). */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLang] = useState<Lang>(initial);
  const setLanguage = useCallback((l: Lang) => { setLang(l); try { window.localStorage.setItem(KEY, l); } catch { /* ignore */ } }, []);
  useLayoutEffect(() => { startTranslator(language); }, [language]);
  useEffect(() => { document.documentElement.dataset.lang = language; }, [language]);
  const value = useMemo(() => ({ language, setLanguage }), [language, setLanguage]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export const useLanguage = () => useContext(LanguageContext);
