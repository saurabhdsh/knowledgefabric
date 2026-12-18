import { forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY, SimulationNodeDatum } from 'd3';
import type { Positions, Topology } from './graphModel';

type Vertex = Topology['nodes'][number] & SimulationNodeDatum;

// D3 mutates both arrays. Only pass the detached topology, never React state.
export function createLayout({ nodes, edges }: Topology) {
  const ticks = nodes.length > 1000 ? 48 : 80;
  const simulation = forceSimulation<Vertex>(nodes).stop()
    .force('links', forceLink<Vertex, Topology['edges'][number]>(edges).id(n => n.id).distance(90))
    .force('charge', forceManyBody().strength(-240).distanceMax(480))
    .force('x', forceX().strength(0.035))
    .force('y', forceY().strength(0.085))
    .force('collision', forceCollide<Vertex>().radius(n => n.type === 'entity' ? 19 : 32))
    .alphaDecay(1 - Math.pow(0.015, 1 / ticks));

  let remaining = ticks;
  return {
    step() {
      simulation.tick();
      return --remaining <= 0;
    },
    positions(): Positions {
      return new Map(simulation.nodes().map(n => [n.id, { x: n.x!, y: n.y! }]));
    },
  };
}
