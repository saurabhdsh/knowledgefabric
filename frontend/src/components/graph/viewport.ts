import { drag, pointer, select, zoom, zoomIdentity } from 'd3';
import { drawGraph, Highlights, radiusAt, Scene } from './drawGraph';
import { fit, GraphEdge, GraphNode, Point, segmentDistanceSquared } from './graphModel';

export function createViewport(
  canvas: HTMLCanvasElement,
  zoomLabel: HTMLElement,
  selectItem: (node: GraphNode | null, edge: GraphEdge | null) => void,
) {
  const ctx = canvas.getContext('2d', { alpha: false })!;
  const surface = select(canvas);
  let scene: Scene | undefined;
  let options: Highlights;
  let view = zoomIdentity;
  let width = canvas.clientWidth, height = canvas.clientHeight;
  let frame = 0, lastPaint = -Infinity;
  let disposed = false;
  let autoFit = true;

  function paint(time: number) {
    frame = 0;
    if (!scene || disposed) return;
    if (options.presenting && time - lastPaint < 32) {
      invalidate();
      return;
    }
    lastPaint = time;
    const ratio = Math.min(window.devicePixelRatio || 1, options.presenting ? 1 : 1.5);
    const w = Math.round(width * ratio), h = Math.round(height * ratio);
    // Resizing clears a canvas, so only do it in the same frame as the redraw.
    if (canvas.width !== w) canvas.width = w;
    if (canvas.height !== h) canvas.height = h;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    drawGraph(ctx, width, height, view, scene, options);
    const label = `${Math.round(view.k * 100)}%`;
    if (zoomLabel.textContent !== label) zoomLabel.textContent = label;
  }

  function invalidate() {
    if (!frame && !disposed) frame = requestAnimationFrame(paint);
  }

  function nodeAt(px: number, py: number) {
    if (!scene) return;
    for (const vertex of scene.vertices) {
      const dx = view.applyX(vertex.point.x) - px, dy = view.applyY(vertex.point.y) - py;
      if (dx * dx + dy * dy <= (radiusAt(vertex, view.k) + 4) ** 2) return vertex;
    }
  }

  const pan = zoom<HTMLCanvasElement, unknown>()
    .scaleExtent([0.01, 8]).duration(0).clickDistance(3)
    .on('zoom', event => {
      view = event.transform;
      autoFit = false;
      invalidate();
    });

  function fitAll() {
    if (!scene) return;
    const target = fit(scene.vertices.map(v => v.point), width, height);
    surface.call(pan.transform, zoomIdentity.translate(target.x, target.y).scale(target.k));
    autoFit = true;
  }

  const move = drag<HTMLCanvasElement, unknown, (Point & { point: Point }) | null>()
    .container(canvas).clickDistance(3)
    .subject(event => {
      const vertex = nodeAt(event.x, event.y);
      if (!vertex) return null;
      const { point } = vertex;
      return { point, x: view.applyX(point.x), y: view.applyY(point.y) };
    })
    .on('drag', event => {
      event.subject.point.x = view.invertX(event.x);
      event.subject.point.y = view.invertY(event.y);
      autoFit = false;
      invalidate();
    });

  surface.call(move).call(pan)
    .on('mousemove.graph', event => {
      if (event.buttons || options?.presenting) return;
      const vertex = nodeAt(...pointer(event, canvas));
      canvas.title = vertex ? `${vertex.node.label} (${vertex.node.type})` : '';
      canvas.style.cursor = vertex ? 'pointer' : 'grab';
    })
    .on('click.graph', event => {
      if (!scene || event.defaultPrevented) return;
      const [px, py] = pointer(event, canvas);
      const vertex = nodeAt(px, py);
      if (vertex) return selectItem(vertex.node, null);
      const p = { x: view.invertX(px), y: view.invertY(py) };
      let best = (6 / view.k) ** 2;
      let edge: GraphEdge | null = null;
      scene.batches.forEach(links => {
        for (const link of links) {
          const distance = segmentDistanceSquared(p, link.a.point, link.b.point);
          if (distance < best) {
            best = distance;
            edge = link.edge;
          }
        }
      });
      selectItem(null, edge);
    });

  const observer = new ResizeObserver(() => {
    const dx = canvas.clientWidth - width, dy = canvas.clientHeight - height;
    if (!dx && !dy) return;
    width += dx;
    height += dy;
    if (autoFit) fitAll();
    else surface.call(pan.translateBy, dx / (2 * view.k), dy / (2 * view.k));
  });
  observer.observe(canvas);

  return {
    update(next: Scene, highlights: Highlights) {
      const refit = !scene || scene.vertices.length !== next.vertices.length;
      scene = next;
      options = highlights;
      if (refit) fitAll();
      else invalidate();
    },
    fitAll,
    scale(factor: number) { surface.call(pan.scaleBy, factor); },
    center(id: string) {
      const vertex = scene?.byId.get(id);
      if (!vertex) return;
      const { x, y } = vertex.point;
      surface.call(pan.transform, zoomIdentity.translate(width / 2, height / 2)
        .scale(Math.max(1, view.k)).translate(-x, -y));
    },
    destroy() {
      disposed = true;
      observer.disconnect();
      cancelAnimationFrame(frame);
      surface.on('.drag', null).on('.zoom', null).on('.graph', null);
    },
  };
}
