import { useEffect, useState } from 'react';
import { getToken } from '../../services/http';

export function EvidenceImage({ url, ar = false }: { url: string; ar?: boolean }) {
  const [src, setSrc] = useState('');
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl = '';
    setSrc(''); setFailed(false);
    const token = getToken();
    if (!url.startsWith('/api/issues/')) { setFailed(true); return; }
    fetch(url, { signal: controller.signal, headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then(r => { if (!r.ok || !r.headers.get('content-type')?.startsWith('image/')) throw Error('Evidence unavailable'); return r.blob(); })
      .then(blob => { if (!controller.signal.aborted) { objectUrl = URL.createObjectURL(blob); setSrc(objectUrl); } })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [url]);
  if (failed) return <p>{ar ? 'تعذر تحميل الصورة المحفوظة' : 'Could not load the saved screenshot.'}</p>;
  if (!src) return <p>{ar ? 'جار تحميل الصورة…' : 'Loading screenshot…'}</p>;
  return <a href={src} target="_blank" rel="noreferrer"><img src={src} alt={ar ? 'دليل مصور للمشكلة' : 'Captured issue evidence'} style={{ display: 'block', maxWidth: '100%', height: 'auto', borderRadius: 8 }} /></a>;
}
