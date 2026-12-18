import React, { useEffect, useMemo, useState } from 'react';
import ResultPage from './ResultPage';

export type RelationBond = {
  id?: string;
  source: string;
  label: string;
  target: string;
  meta?: string;
  dimmed?: boolean;
};

type RelationBondGalleryProps = {
  title?: string;
  subtitle?: string;
  bonds: RelationBond[];
  /** Highlight bonds touching this entity label */
  focusEntity?: string | null;
  emptyLabel?: string;
  selectedId?: string | null;
  onBondClick?: (bond: RelationBond) => void;
};

function norm(value: string): string {
  return value.trim().toLowerCase();
}

function initials(name: string): string {
  const parts = name.replace(/[_-]+/g, ' ').trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0] ?? ''}${parts[1][0] ?? ''}`.toUpperCase();
}

function BondCard({
  bond,
  selected,
  dimmed,
  onClick,
}: {
  bond: RelationBond;
  selected?: boolean;
  dimmed: boolean;
  onClick?: () => void;
}) {
  const className = `or-bond ${dimmed ? 'is-dimmed' : ''} ${selected ? 'is-selected' : ''} ${onClick ? 'or-bond--interactive' : ''}`;

  const body = (
    <>
      <div className="or-bond__node or-bond__node--source" title={bond.source}>
        <span className="or-bond__orb" aria-hidden>
          {initials(bond.source)}
        </span>
        <span className="or-bond__name">{bond.source}</span>
      </div>

      <div className="or-bond__bridge">
        <div className="or-bond__label" title={bond.label}>
          <span className="or-bond__label-text">{bond.label}</span>
          {bond.meta ? <span className="or-bond__meta">{bond.meta}</span> : null}
        </div>
      </div>

      <div className="or-bond__node or-bond__node--target" title={bond.target}>
        <span className="or-bond__orb or-bond__orb--target" aria-hidden>
          {initials(bond.target)}
        </span>
        <span className="or-bond__name">{bond.target}</span>
      </div>
    </>
  );

  if (onClick) {
    return (
      <button type="button" className={className} aria-pressed={selected} onClick={onClick}>
        {body}
      </button>
    );
  }

  return (
    <article className={className}>
      {body}
    </article>
  );
}

const bondText = (bond: RelationBond) => `${bond.source} ${bond.label} ${bond.target} ${bond.meta ?? ''}`;

const RelationBondGallery: React.FC<RelationBondGalleryProps> = ({
  title = 'Relationship constellation',
  subtitle = 'Source, relationship and target',
  bonds,
  focusEntity = null,
  emptyLabel = 'No relationships in this result.',
  selectedId = null,
  onBondClick,
}) => {
  const [filter, setFilter] = useState<string | null>(null);

  const sources = useMemo(() => {
    const byKey = new Map<string, string>();
    bonds.forEach((b) => {
      const raw = (b.source ?? '').trim();
      if (!raw) return;
      const key = norm(raw);
      if (!byKey.has(key)) byKey.set(key, raw);
    });
    return Array.from(byKey.values()).sort((a, b) => a.localeCompare(b));
  }, [bonds]);

  useEffect(() => {
    if (filter && !sources.includes(filter)) setFilter(null);
  }, [sources, filter]);

  const focusKey = focusEntity ? norm(focusEntity) : '';
  const filterKey = filter ? norm(filter) : '';
  const visible = useMemo(() => filterKey
    ? bonds.filter(b => norm(b.source) === filterKey)
    : bonds, [bonds, filterKey]);

  if (bonds.length === 0) {
    return <p className="text-sm text-[#8b9cb0]">{emptyLabel}</p>;
  }

  return (
    <div className="or-bond-gallery">
      <div className="flex flex-wrap items-end justify-between gap-3 mb-4">
        <div>
          <h3 className="text-sm font-semibold text-[#e8edf4] tracking-tight">{title}</h3>
          <p className="text-[12px] text-[#8b9cb0] mt-1 max-w-xl">{subtitle}</p>
        </div>
        <p className="text-[11px] uppercase tracking-[0.16em] text-[#5ec8f2]/80">
          {!filter
            ? `${bonds.length} bond${bonds.length === 1 ? '' : 's'}`
            : `${visible.length} of ${bonds.length} bonds`}
        </p>
      </div>

      {sources.length > 1 && (
        <div className="mb-4" role="group" aria-label="Filter by source entity">
          <ResultPage items={sources} label="sources" size={12} searchText={norm}>
            {page => (
              <div className="or-bond-filters">
                <button type="button" className={`or-bond-chip ${!filter ? 'is-active' : ''}`}
                  aria-pressed={!filter} onClick={() => setFilter(null)}>All sources</button>
                {page.map(src => (
                  <button key={src} type="button"
                    className={`or-bond-chip ${filter === src ? 'is-active' : ''}`}
                    aria-pressed={filter === src} onClick={() => setFilter(src)}>
                    From {src}
                  </button>
                ))}
              </div>
            )}
          </ResultPage>
          {filter && sources.length > 12 && (
            <button type="button" onClick={() => setFilter(null)} className="mt-2 text-xs text-cyan-200">
              Clear source: {filter} ×
            </button>
          )}
        </div>
      )}

      {visible.length === 0 ? (
        <p className="text-sm text-[#8b9cb0]">No bonds from this source.</p>
      ) : (
        <ResultPage key={filterKey} items={visible} label="relationships" size={16} searchText={bondText}>
          {page => (
            <div className="or-bond-grid">
              {page.map((bond, i) => (
                <BondCard
                  key={bond.id ?? `${bond.source}-${bond.label}-${bond.target}-${i}`}
                  bond={bond}
                  dimmed={Boolean(bond.dimmed || (focusKey && norm(bond.source) !== focusKey && norm(bond.target) !== focusKey))}
                  selected={Boolean(selectedId && bond.id === selectedId)}
                  onClick={onBondClick ? () => onBondClick(bond) : undefined}
                />
              ))}
            </div>
          )}
        </ResultPage>
      )}
    </div>
  );
};

export default RelationBondGallery;
