import { fit as fitGraph, segmentDistanceSquared, topology } from './graphModel';
import { buildScene, drawGraph } from './drawGraph';

const graph = {
  nodes: [
    { id: 'a', type: 'fabric', label: 'Fabric', properties: { document: 'private' } },
    { id: 'b', type: 'collection', label: 'Collection' },
  ],
  edges: [
    { source: 'a', target: 'b', relation: 'contains', properties: { evidence: 'private' } },
    { source: 'a', target: 'missing', relation: 'mentions' },
  ],
};

test('the force layout receives detached topology without evidence or dangling links', () => {
  const input = topology(graph);
  expect(input.edges).toEqual([{ source: 'a', target: 'b' }]);
  expect(input.nodes[0]).toEqual({ id: 'a', type: 'fabric' });
  input.edges[0].source = input.nodes[0];
  input.nodes[0].x = 25;
  expect(graph.edges[0].source).toBe('a');
  expect(graph.nodes[0].x).toBeUndefined();
});

test('fit centers singletons and includes extreme points with padding', () => {
  const p = { x: -130, y: 251 };
  const single = fitGraph([p], 800, 500);
  expect(single.x + p.x * single.k).toBeCloseTo(400);
  expect(single.y + p.y * single.k).toBeCloseTo(250);
  const points = [p, { x: 8000, y: -5000 }];
  const view = fitGraph(points, 800, 500);
  for (const point of points) {
    expect(Math.abs(view.x + point.x * view.k - 400)).toBeLessThanOrEqual(346);
    expect(Math.abs(view.y + point.y * view.k - 250)).toBeLessThanOrEqual(201);
  }
});

test('edge hit-testing clamps to the segment, including coincident endpoints', () => {
  const a = { x: 0, y: 0 }, b = { x: 10, y: 0 };
  expect(segmentDistanceSquared({ x: 5, y: 2 }, a, b)).toBe(4);
  expect(segmentDistanceSquared({ x: 13, y: 4 }, a, b)).toBe(25);
  expect(segmentDistanceSquared(b, a, a)).toBe(100);
});

test('search and selection only change paint, not positions or edge identity', () => {
  const points = new Map([['a', { x: 200, y: 100 }], ['b', { x: 400, y: 100 }]]);
  const scene = buildScene(graph, points);
  const ctx = {
    fillRect: jest.fn(), stroke: jest.fn(), fill: jest.fn(), beginPath: jest.fn(),
    arc: jest.fn(), moveTo: jest.fn(), lineTo: jest.fn(), fillText: jest.fn(),
    measureText: () => ({ width: 80 }),
  };
  const options = { node: null, edge: null, matches: new Set(), presenting: true, labels: false };
  const paint = () => drawGraph(ctx, 800, 450, { x: 0, y: 0, k: 1 }, scene, options);
  paint();
  expect(ctx.fillText).not.toHaveBeenCalled();
  options.matches.add('b');
  paint();
  expect(ctx.fillText).toHaveBeenCalledWith('Collection', expect.any(Number), expect.any(Number));
  options.edge = graph.edges[0];
  paint();
  expect(ctx.fillText).toHaveBeenCalledWith('Fabric', expect.any(Number), expect.any(Number));
  expect(scene.byId.get('a').degree).toBe(1);
  expect(points.get('a')).toEqual({ x: 200, y: 100 });
  expect(points.get('b')).toEqual({ x: 400, y: 100 });
});
