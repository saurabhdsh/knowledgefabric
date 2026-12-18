import { createLayout } from './layout';
import type { Topology } from './graphModel';

// Publish one settled layout. No intermediate simulation frames to encode.
globalThis.onmessage = ({ data }: MessageEvent<Topology>) => {
  const layout = createLayout(data);
  while (!layout.step()) {
    // This worker is terminated if the user switches graphs.
  }
  globalThis.postMessage(layout.positions());
};
