import { useEffect, useState } from 'react';
import { Graph, Positions, topology } from './graphModel';
import { createLayout } from './layout';

export function useGraphLayout(nodes: Graph['nodes'], edges: Graph['edges']) {
  const [positions, setPositions] = useState<Positions | null>(null);

  useEffect(() => {
    const input = topology({ nodes, edges });
    let worker: Worker | undefined;
    let frame = 0;

    // Some enterprise CSPs disable workers. Yield to the UI between small
    // batches and still publish only the final frame in that case.
    function fallback() {
      worker?.terminate();
      const layout = createLayout(input);
      function step() {
        const deadline = performance.now() + 6;
        do {
          if (layout.step()) {
            setPositions(layout.positions());
            return;
          }
        } while (performance.now() < deadline);
        frame = requestAnimationFrame(step);
      }
      frame = requestAnimationFrame(step);
    }

    try {
      worker = new Worker(new URL('./layout.worker.ts', import.meta.url));
      worker.onmessage = (event: MessageEvent<Positions>) => {
        worker?.terminate();
        setPositions(event.data);
      };
      worker.onerror = event => {
        event.preventDefault();
        fallback();
      };
      worker.postMessage(input);
    } catch {
      fallback();
    }
    return () => {
      worker?.terminate();
      cancelAnimationFrame(frame);
    };
  }, [nodes, edges]);
  return positions;
}
