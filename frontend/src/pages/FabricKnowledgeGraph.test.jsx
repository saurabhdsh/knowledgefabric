import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import FabricKnowledgeGraph from './FabricKnowledgeGraph';
import { apiRequest } from '../utils/api';
import { platformApi } from '../utils/platformApi';

jest.mock('../utils/api');
jest.mock('../utils/platformApi');
jest.mock('../components/RelationshipGovernancePanel', () => () => null);
jest.mock('../components/graph/GraphCanvas', () => () => <canvas />);

test('server view resolution and historical jobs never replay graph loads', async () => {
  global.IS_REACT_ACT_ENVIRONMENT = true;
  const host = document.createElement('div');
  const root = createRoot(host);
  const job = { id: 'old', job_type: 'graph_build', status: 'ready', completed_at: '2026-01-01' };
  const jobs = [job];
  platformApi.listFabricJobs.mockImplementation(async () => jobs.slice());
  apiRequest.mockResolvedValue({
    ok: true,
    json: async () => ({ success: true, data: { active_view: 'data', nodes: [], edges: [] } }),
  });
  const refresh = () => act(async () => {
    Array.from(host.querySelectorAll('button')).find(b => b.textContent.includes('Refresh jobs')).click();
  });
  const mount = () => root.render(
    <MemoryRouter initialEntries={['/demo']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Routes><Route path="/:fabricId" element={<FabricKnowledgeGraph />} /></Routes>
    </MemoryRouter>
  );
  try {
    await act(async () => mount());
    const canvas = host.querySelector('canvas');
    expect(canvas).not.toBeNull();
    await refresh();
    expect(host.querySelector('canvas')).toBe(canvas);
    expect(apiRequest.mock.calls.map(([url]) => url)).toEqual([
      'api/v1/knowledge/demo/knowledge-graph?include_llm=false',
      'api/v1/knowledge/demo/knowledge-graph?include_llm=true',
    ]);
    jobs.unshift({ ...job, id: 'new' });
    await refresh();
    await refresh();
    expect(apiRequest).toHaveBeenCalledTimes(4);
  } finally {
    await act(async () => root.unmount());
    delete global.IS_REACT_ACT_ENVIRONMENT;
  }
});
