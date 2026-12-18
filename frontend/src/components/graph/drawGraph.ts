import type { Graph, GraphEdge, GraphNode, GraphNodeType, Point, Positions } from './graphModel';

const colors: Record<GraphNodeType, string> = {
  fabric: '#fbbf24', workspace: '#fbbf24', class: '#a78bfa',
  collection: '#34d399', entity: '#67e8f9', code: '#94a3b8',
};

function lineColor(relation: string) {
  if (relation === 'mentions') return '#22d3ee';
  if (relation === 'related_to') return '#e879f9';
  if (['references', 'contains', 'includes'].includes(relation)) return '#34d399';
  return '#fbbf24';
}

type Vertex = {
  node: GraphNode;
  point: Point;
  radius: number;
  degree: number;
  label: string;
};
type Link = { edge: GraphEdge; a: Vertex; b: Vertex };

export function buildScene(graph: Graph, positions: Positions) {
  const byId = new Map<string, Vertex>();
  for (const node of graph.nodes) {
    const point = positions.get(node.id);
    if (!point) continue;
    const base = node.type === 'fabric' ? 16 : ['class', 'collection'].includes(node.type) ? 10 : 5;
    const radius = base + Math.min(4, Math.log2(Math.max(1, node.weight || 1)));
    const label = node.label.length > 28 ? `${node.label.slice(0, 27)}…` : node.label;
    byId.set(node.id, { node, point, radius, degree: 0, label });
  }
  const batches = new Map<string, Link[]>();
  for (const edge of graph.edges) {
    const a = byId.get(edge.source), b = byId.get(edge.target);
    if (!a || !b) continue;
    a.degree++;
    b.degree++;
    const color = lineColor(edge.relation);
    if (!batches.has(color)) batches.set(color, []);
    batches.get(color)!.push({ edge, a, b });
  }
  const vertices = Array.from(byId.values()).sort((a, b) => b.radius - a.radius || b.degree - a.degree);
  return { vertices, byId, batches };
}

export type Scene = ReturnType<typeof buildScene>;
export interface Highlights {
  node: GraphNode | null;
  edge: GraphEdge | null;
  matches: Set<string>;
  presenting: boolean;
  labels: boolean;
}

export function radiusAt(vertex: Vertex, k: number) {
  return Math.max(3, vertex.radius * Math.min(1.6, Math.sqrt(k)));
}

export function drawGraph(
  ctx: CanvasRenderingContext2D, width: number, height: number,
  view: Point & { k: number }, scene: Scene, options: Highlights,
) {
  const { x, y, k } = view;
  const { presenting, node, edge, matches } = options;
  ctx.fillStyle = '#09121e';
  ctx.fillRect(0, 0, width, height);
  const focus = new Set<string>();
  if (node) focus.add(node.id);
  if (edge) {
    focus.add(edge.source);
    focus.add(edge.target);
  }
  const active: Link[] = [];
  const neighbors = new Set<string>();

  // One stroke per relationship color, regardless of the number of links.
  ctx.lineWidth = presenting ? 1.65 : 1.2;
  ctx.globalAlpha = focus.size ? 0.15 : presenting ? 0.62 : 0.42;
  scene.batches.forEach((links, color) => {
    ctx.strokeStyle = color;
    ctx.beginPath();
    for (const link of links) {
      const { a, b } = link;
      if (link.edge === edge || (node && (a.node === node || b.node === node))) {
        active.push(link);
        neighbors.add(a.node.id);
        neighbors.add(b.node.id);
        continue;
      }
      const ax = x + a.point.x * k, ay = y + a.point.y * k;
      const bx = x + b.point.x * k, by = y + b.point.y * k;
      if (Math.max(ax, bx) < 0 || Math.min(ax, bx) > width ||
          Math.max(ay, by) < 0 || Math.min(ay, by) > height) continue;
      ctx.moveTo(ax, ay);
      ctx.lineTo(bx, by);
    }
    ctx.stroke();
  });
  ctx.globalAlpha = 1;
  ctx.lineWidth = 2.4;
  for (const { a, b, edge: relation } of active) {
    const ax = x + a.point.x * k, ay = y + a.point.y * k;
    const bx = x + b.point.x * k, by = y + b.point.y * k;
    const angle = Math.atan2(by - ay, bx - ax);
    const tipX = bx - Math.cos(angle) * (radiusAt(b, k) + 4);
    const tipY = by - Math.sin(angle) * (radiusAt(b, k) + 4);
    ctx.strokeStyle = lineColor(relation.relation);
    ctx.beginPath();
    ctx.moveTo(ax, ay);
    ctx.lineTo(bx, by);
    for (const side of [-0.55, 0.55]) {
      ctx.moveTo(tipX, tipY);
      ctx.lineTo(tipX - 9 * Math.cos(angle + side), tipY - 9 * Math.sin(angle + side));
    }
    ctx.stroke();
  }

  const candidates: Vertex[] = [];
  const priority: Vertex[] = [];
  const rows = new Map<number, Array<Point & { radius: number }>>();
  for (const vertex of scene.vertices) {
    const { point, node: item } = vertex;
    const cx = x + point.x * k, cy = y + point.y * k;
    const r = radiusAt(vertex, k);
    if (cx < -r || cy < -r || cx > width + r || cy > height + r) continue;
    const selected = focus.has(item.id), match = matches.has(item.id);
    // Index node bounds by screen row so label checks stay local when zoomed.
    const radius = r + (selected || match ? 5 : 1);
    for (let row = Math.floor((cy - radius) / 32); row <= (cy + radius) / 32; row++) {
      if (!rows.has(row)) rows.set(row, []);
      rows.get(row)!.push({ x: cx, y: cy, radius });
    }
    if (selected) priority.unshift(vertex);
    else if (match || (options.labels && neighbors.has(item.id))) priority.push(vertex);
    else if (options.labels) candidates.push(vertex);
    const color = colors[item.type];
    ctx.globalAlpha = focus.size && !selected && !match && !neighbors.has(item.id) ? 0.4 : 1;
    ctx.fillStyle = color;
    ctx.strokeStyle = '#09121e';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    if (r >= 9) {
      ctx.fillStyle = '#09121e';
      ctx.beginPath();
      ctx.arc(cx, cy, r * 0.48, 0, Math.PI * 2);
      ctx.fill();
    }
    if (selected || match) {
      ctx.strokeStyle = selected ? '#ffffff' : '#fb7185';
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(cx, cy, r + 4, 0, Math.PI * 2);
      ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
  const fontSize = presenting ? 16 : 13;
  ctx.font = `600 ${fontSize}px system-ui, sans-serif`;
  ctx.textBaseline = 'middle';
  const budget = Math.min(presenting ? 36 : 70, Math.ceil(width * height / (presenting ? 22000 : 10500)));
  const placed: Array<Point & { width: number }> = [];
  // Prefer the selected nodes, then matches, neighbors and hubs. Bound work
  // even when thousands of nodes project onto the same small screen area.
  for (const vertex of priority.concat(candidates).slice(0, budget * 5)) {
    const { point, label, node: item } = vertex;
    const w = Math.ceil(ctx.measureText(label).width) + 12;
    const left = Math.round(Math.max(2, Math.min(width - w - 2, x + point.x * k - w / 2)));
    const offset = radiusAt(vertex, k) + fontSize / 2 + 10;
    const cy = y + point.y * k;
    const selected = focus.has(item.id);
    const mid = [Math.round(cy + offset), Math.round(cy - offset)].find(center => {
      const half = fontSize / 2 + 4;
      if (center < half || center + half > height) return false;
      if (placed.some(box => Math.abs(box.y - center) < fontSize + 10 &&
        box.x < left + w + 3 && box.x + box.width + 3 > left)) return false;
      if (selected) return true;
      for (let row = Math.floor((center - half) / 32); row <= (center + half) / 32; row++) {
        if (rows.get(row)?.some(p => Math.abs(p.y - center) < p.radius + half &&
          p.x + p.radius > left && p.x - p.radius < left + w)) return false;
      }
      return true;
    });
    if (mid === undefined) continue;
    placed.push({ x: left, y: mid, width: w });
    ctx.fillStyle = selected ? '#e2f5ff' : '#09121e';
    ctx.fillRect(left, mid - fontSize / 2 - 3, w, fontSize + 6);
    ctx.fillStyle = selected ? '#09121e' : matches.has(item.id) ? '#fda4af' : '#e2edf8';
    ctx.fillText(label, left + 6, mid);
    if (placed.length >= budget) break;
  }
}
