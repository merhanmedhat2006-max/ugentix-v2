import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Select } from '../ui';
import './docs.css';

export interface DocsNavItem { id: string; title: string }

/** Documentation navigation: sticky list on large screens, a dropdown on small ones. Highlights the section in view. */
export function DocsNav({ items }: { items: DocsNavItem[] }) {
  const [active, setActive] = useState(items[0]?.id ?? '');
  const navigate = useNavigate();

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible[0]) setActive(visible[0].target.id);
      },
      { rootMargin: '-90px 0px -65% 0px' },
    );
    items.forEach((i) => { const el = document.getElementById(i.id); if (el) observer.observe(el); });
    return () => observer.disconnect();
  }, [items]);

  return (
    <>
      <div className="docs-nav docs-nav--select">
        <Select
          label="Jump to section"
          value={active}
          onChange={(e) => { setActive(e.target.value); navigate({ hash: `#${e.target.value}` }); }}
          options={items.map((i) => ({ value: i.id, label: i.title }))}
        />
      </div>
      <nav className="docs-nav docs-nav--list" aria-label="Documentation">
        <ul>
          {items.map((i) => (
            <li key={i.id}>
              <Link to={{ hash: `#${i.id}` }} className={active === i.id ? 'is-active' : ''} aria-current={active === i.id ? 'location' : undefined}>
                {i.title}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </>
  );
}
