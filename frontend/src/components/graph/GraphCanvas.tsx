import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowsPointingInIcon, ArrowsPointingOutIcon, MagnifyingGlassIcon, MinusIcon,
  PlusIcon, PresentationChartLineIcon, ShareIcon, ViewfinderCircleIcon, XMarkIcon,
} from '@heroicons/react/24/outline';
import type { Graph, GraphEdge, GraphNode } from './graphModel';
import { buildScene } from './drawGraph';
import { useGraphLayout } from './useGraphLayout';
import { createViewport } from './viewport';

interface Props extends Graph {
  name: string;
  visible: Graph;
  selectedNode: GraphNode | null;
  selectedEdge: GraphEdge | null;
  onSelect: (node: GraphNode | null, edge: GraphEdge | null) => void;
  legend: Array<{ key: string; label: string; kind: 'node' | 'edge'; swatchClass: string }>;
  children: React.ReactNode;
}

const button = 'inline-flex h-9 shrink-0 items-center justify-center gap-2 rounded-lg border border-slate-700 px-2.5 text-sm font-medium text-slate-200 hover:bg-slate-700 focus-visible:outline-cyan-300';

export default function GraphCanvas({
  nodes, edges, name, visible, selectedNode, selectedEdge, onSelect, legend, children,
}: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const zoomLabel = useRef<HTMLSpanElement>(null);
  const viewport = useRef<ReturnType<typeof createViewport>>();
  const [presenting, setPresenting] = useState(false);
  const [labels, setLabels] = useState(true);
  const [search, setSearch] = useState('');
  const positions = useGraphLayout(nodes, edges);
  const scene = useMemo(() => positions && buildScene(visible, positions), [visible, positions]);
  const query = search.trim().toLowerCase();
  const matches = useMemo(() => new Set(query
    ? visible.nodes.filter(n => n.label.toLowerCase().includes(query)).map(n => n.id)
    : []), [query, visible.nodes]);

  useLayoutEffect(() => {
    const controller = createViewport(canvas.current!, zoomLabel.current!, onSelect);
    viewport.current = controller;
    return () => controller.destroy();
  }, [onSelect]);

  useLayoutEffect(() => {
    if (scene) viewport.current?.update(scene, {
      node: selectedNode, edge: selectedEdge, matches, presenting, labels,
    });
  }, [scene, selectedNode, selectedEdge, matches, presenting, labels, onSelect]);

  useEffect(() => {
    if (!presenting) return;
    function exit(event: KeyboardEvent) {
      if (event.key === 'Escape') setPresenting(false);
    }
    window.addEventListener('keydown', exit);
    return () => window.removeEventListener('keydown', exit);
  }, [presenting]);

  function nextMatch() {
    if (!matches.size || !scene) return;
    const ids = Array.from(matches);
    const index = selectedNode ? ids.indexOf(selectedNode.id) : -1;
    const id = ids[(index + 1) % ids.length];
    viewport.current?.center(id);
    onSelect(scene.byId.get(id)!.node, null);
  }

  const degree = selectedNode ? scene?.byId.get(selectedNode.id)?.degree ?? 0 : 0;
  const summary = selectedNode
    ? `${selectedNode.label}  ·  ${selectedNode.type}  ·  ${degree} ${degree === 1 ? 'connection' : 'connections'}`
    : selectedEdge && `${scene?.byId.get(selectedEdge.source)?.node.label ?? selectedEdge.source}  →  ${selectedEdge.relation}  →  ${scene?.byId.get(selectedEdge.target)?.node.label ?? selectedEdge.target}`;

  return (
    <section aria-label="Knowledge graph canvas" className={presenting
      ? 'fixed inset-0 z-[60] flex flex-col overflow-auto overscroll-contain bg-[#101b29]'
      : 'mb-4 overflow-hidden rounded-2xl border border-slate-700 bg-[#101b29]'}>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
        <div className="flex min-w-0 items-center gap-3">
          <span className="rounded-xl bg-cyan-400/10 p-2 text-cyan-300"><ShareIcon className="h-5 w-5" /></span>
          <div className="min-w-0">
            <h2 className="truncate text-base font-semibold text-slate-50">{name}</h2>
            <p className="text-xs tabular-nums text-slate-300">
              {visible.nodes.length.toLocaleString()} nodes · {visible.edges.length.toLocaleString()} relationships
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex h-9 w-56 items-center gap-2 rounded-lg border border-slate-700 bg-[#09121e] px-2.5">
            <MagnifyingGlassIcon className="h-4 w-4 text-slate-400" />
            <input type="search" value={search} onChange={e => setSearch(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') nextMatch(); }}
              className="min-w-0 flex-1 !bg-transparent text-sm outline-none focus-visible:ring-1 focus-visible:ring-cyan-300"
              aria-label="Search nodes" placeholder="Find a node" />
            {query && <button type="button" onClick={nextMatch} disabled={!matches.size || !scene}
              title="Center next result (Enter)" className="shrink-0 text-xs text-cyan-200">{matches.size} ↵</button>}
          </div>
          <button type="button" aria-pressed={presenting} onClick={() => setPresenting(!presenting)}
            title="Full-window graph with larger labels and lower rendering load for screen sharing"
            className="inline-flex h-9 items-center gap-2 rounded-lg bg-cyan-300 px-3 text-sm font-semibold text-slate-950 hover:bg-cyan-200">
            {presenting ? <ArrowsPointingInIcon className="h-4 w-4" /> : <PresentationChartLineIcon className="h-5 w-5" />}
            {presenting ? 'Exit presentation' : 'Present'}
          </button>
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 px-3 py-2">
        <div className="flex flex-wrap items-center gap-3 text-sm text-slate-200">{children}</div>
        <div className="flex items-center gap-1.5">
          <button type="button" aria-pressed={labels} onClick={() => setLabels(!labels)}
            className={`${button} ${labels ? 'bg-cyan-300/10 !text-cyan-200' : ''}`}>Labels</button>
          <button type="button" aria-label="Zoom out" onClick={() => viewport.current?.scale(0.8)} className={button}>
            <MinusIcon className="h-4 w-4" />
          </button>
          <span ref={zoomLabel} className="w-12 text-center font-mono text-xs text-slate-200" />
          <button type="button" aria-label="Zoom in" onClick={() => viewport.current?.scale(1.25)} className={button}>
            <PlusIcon className="h-4 w-4" />
          </button>
          <button type="button" onClick={() => viewport.current?.fitAll()} className={button} title="Fit visible graph">
            <ViewfinderCircleIcon className="h-5 w-5" /> Fit
          </button>
        </div>
      </div>
      <div className={`relative bg-[#09121e] ${presenting ? 'min-h-[250px] flex-1' : 'h-[60vh] min-h-[380px] max-h-[780px]'}`}>
        <canvas ref={canvas} className="absolute inset-0 h-full w-full touch-none cursor-grab"
          aria-label={`Interactive graph of ${name}. Search for a node and press Enter to select it.`} />
        {(!positions || !visible.nodes.length) && (
          <div role="status" className="pointer-events-none absolute inset-0 grid place-items-center p-6 text-sm text-slate-300">
            {!visible.nodes.length ? 'No nodes in this view. Check your filters or focus.' : 'Arranging graph…'}
          </div>
        )}
      </div>
      <div className="flex min-h-[44px] items-center gap-2 border-t border-white/10 px-4 text-sm text-slate-200">
        {summary ? <>
          <button type="button" aria-label="Clear selection" onClick={() => onSelect(null, null)} className="rounded p-1 hover:bg-slate-700">
            <XMarkIcon className="h-4 w-4" />
          </button>
          <span aria-live="polite" title={summary} className="truncate text-cyan-100">{summary}</span>
        </> : <>
          <ArrowsPointingOutIcon className="h-4 w-4 shrink-0 text-cyan-300" />
          <span className="py-2 text-slate-300">{presenting ? 'Presentation mode · Esc to exit' : 'Drag to pan or move a node · Scroll to zoom · Select a node or link to inspect'}</span>
        </>}
      </div>
      {!!legend.length && <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-white/10 px-4 py-3 text-xs text-slate-200">
        {legend.map(item => (
          <span key={item.key} className="inline-flex items-center gap-2">
            <span className={`${item.kind === 'node' ? 'h-2.5 w-2.5 rounded-full' : 'h-0.5 w-5'} ${item.swatchClass}`} />
            {item.label}
          </span>
        ))}
      </div>}
    </section>
  );
}
