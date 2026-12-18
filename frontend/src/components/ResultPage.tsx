import React, { useMemo, useState } from 'react';

interface Props<T> {
  items: T[];
  label: string;
  size?: number;
  searchText: (item: T) => string;
  children: (page: T[]) => React.ReactNode;
}

/** Slice before creating elements. A large catalog costs one page of DOM,
 * while search still covers the full set, including off-screen results. */
export default function ResultPage<T>({ items, label, size = 24, searchText, children }: Props<T>) {
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(0);
  const term = query.trim().toLowerCase();
  const matches = useMemo(() => term
    ? items.filter(item => searchText(item).toLowerCase().includes(term))
    : items, [items, searchText, term]);

  if (items.length <= size) return <>{children(items)}</>;
  const last = Math.max(0, Math.ceil(matches.length / size) - 1);
  const current = Math.min(page, last);
  const start = current * size;
  const end = Math.min(start + size, matches.length);
  const button = 'rounded-lg border border-slate-600 px-2.5 py-1.5 hover:bg-slate-700 disabled:opacity-40';
  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-slate-200">
        <input
          type="search"
          aria-label={`Search ${label}`}
          placeholder={`Search ${label}`}
          className="mr-auto min-w-0 w-48 max-w-full rounded-lg border px-3 py-1.5"
          value={query}
          onChange={event => { setQuery(event.target.value); setPage(0); }}
        />
        <span aria-live="polite" className="tabular-nums">
          {matches.length ? `${start + 1}–${end} of ${matches.length}` : 'No matches'}
        </span>
        <button type="button" className={button} aria-label={`Previous ${label}`}
          disabled={!current} onClick={() => setPage(current - 1)}>Previous</button>
        <button type="button" className={button} aria-label={`Next ${label}`}
          disabled={current === last} onClick={() => setPage(current + 1)}>Next</button>
      </div>
      {matches.length > 0 && children(matches.slice(start, end))}
    </>
  );
}
