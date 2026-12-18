export type GraphNodeType = 'fabric' | 'collection' | 'entity' | 'class' | 'code' | 'workspace';

export interface GraphNode {
  id: string;
  label: string;
  type: GraphNodeType;
  weight: number;
  group?: string;
  properties?: Record<string, unknown>;
}

export interface GraphEdge {
  source: string;
  target: string;
  relation: string;
  weight: number;
  properties?: Record<string, unknown>;
}

export interface Graph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface Point {
  x: number;
  y: number;
}

export type Positions = Map<string, Point>;

// Keep labels, evidence and arbitrary property bags out of the worker payload.
export function topology({ nodes, edges }: Graph) {
  const ids = new Set(nodes.map(node => node.id));
  return {
    nodes: nodes.map(({ id, type }) => ({ id, type })),
    edges: edges.filter(e => ids.has(e.source) && ids.has(e.target) && e.source !== e.target)
      .map(({ source, target }) => ({ source, target })),
  };
}

export type Topology = ReturnType<typeof topology>;

export function fit(points: Point[], width: number, height: number) {
  let left = Infinity, top = Infinity, right = -Infinity, bottom = -Infinity;
  for (const p of points) {
    left = Math.min(left, p.x);
    top = Math.min(top, p.y);
    right = Math.max(right, p.x);
    bottom = Math.max(bottom, p.y);
  }
  if (!points.length) return { x: 0, y: 0, k: 1 };
  const k = Math.min(1.6, Math.max(1, width - 110) / Math.max(1, right - left),
    Math.max(1, height - 100) / Math.max(1, bottom - top));
  return { x: (width - (left + right) * k) / 2, y: (height - (top + bottom) * k) / 2, k };
}

export function segmentDistanceSquared(p: Point, a: Point, b: Point) {
  const dx = b.x - a.x, dy = b.y - a.y;
  const t = Math.min(1, Math.max(0, ((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy || 1)));
  return (p.x - a.x - t * dx) ** 2 + (p.y - a.y - t * dy) ** 2;
}
