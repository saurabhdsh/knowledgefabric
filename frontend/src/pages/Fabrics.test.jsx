import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter } from 'react-router-dom';
import { apiRequest } from '../utils/api';
import { getStoredUser } from '../utils/authStorage';
import { platformApi } from '../utils/platformApi';
import Fabrics from './Fabrics';

jest.mock('../utils/api');
jest.mock('../utils/platformApi');
jest.mock('../utils/authStorage', () => ({
  ...jest.requireActual('../utils/authStorage'),
  getStoredUser: jest.fn(),
}));

const items = [
  { id: 'own', name: 'My fabric', owner_id: 'me', tags: [], status: 'active' },
  { id: 'shared', name: 'Shared fabric', owner_id: 'other', tags: [], status: 'active' },
  { id: 'legacy', name: 'Legacy fabric', owner_id: null, tags: [], status: 'active' },
];
const response = (status, body) => ({ ok: status === 200, status, json: async () => body });
const catalog = response(200, { success: true, data: items });
let root, host;
const deleteButton = name => host.querySelector(`[aria-label="Delete ${name}"]`);
const mount = () => root.render(
  <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
    <Fabrics />
  </MemoryRouter>
);

beforeEach(() => {
  global.IS_REACT_ACT_ENVIRONMENT = true;
  host = document.createElement('div');
  root = createRoot(host);
  jest.spyOn(window, 'confirm').mockReturnValue(true);
  getStoredUser.mockReturnValue({ id: 'me', role: 'user' });
  platformApi.listFabricJobs.mockResolvedValue([]);
  apiRequest.mockResolvedValue(catalog);
});

afterEach(async () => {
  await act(async () => root.unmount());
  jest.restoreAllMocks();
  delete global.IS_REACT_ACT_ENVIRONMENT;
});

test('only admins get delete controls for shared and ownerless fabrics', async () => {
  await act(async () => mount());
  expect(deleteButton('My fabric')).not.toBeNull();
  expect(deleteButton('Shared fabric')).toBeNull();
  expect(deleteButton('Legacy fabric')).toBeNull();
  getStoredUser.mockReturnValue({ id: 'me', role: 'admin' });
  await act(async () => mount());
  expect(deleteButton('Shared fabric')).not.toBeNull();
  expect(deleteButton('Legacy fabric')).not.toBeNull();
  window.confirm.mockReturnValue(false);
  await act(async () => deleteButton('Shared fabric').click());
  expect(apiRequest).toHaveBeenCalledTimes(1);
});

test.each([
  [404, { detail: 'Not found' }],
  [403, { detail: 'Forbidden' }],
  [200, { success: false }],
  [200, {}],
])('unconfirmed delete (%s, %j) leaves the card visible', async (status, body) => {
  await act(async () => mount());
  apiRequest.mockResolvedValueOnce(response(status, body));
  await act(async () => deleteButton('My fabric').click());
  expect(host.textContent).toContain('Could not delete');
  expect(deleteButton('My fabric')).not.toBeNull();
});

test('a pending delete keeps the card; stale refresh cannot undo a confirmed delete', async () => {
  await act(async () => mount());
  let finishRefresh, finishDelete;
  apiRequest.mockReturnValueOnce(new Promise(resolve => { finishRefresh = resolve; }));
  const refresh = Array.from(host.querySelectorAll('button')).find(b => b.textContent === 'Refresh');
  await act(async () => refresh.click());
  apiRequest.mockReturnValueOnce(new Promise(resolve => { finishDelete = resolve; }));
  await act(async () => deleteButton('My fabric').click());
  expect(apiRequest).toHaveBeenLastCalledWith('api/v1/knowledge/own', { method: 'DELETE' });
  expect(deleteButton('My fabric')).not.toBeNull();
  await act(async () => finishDelete(response(200, { success: true })));
  expect(deleteButton('My fabric')).toBeNull();
  await act(async () => finishRefresh(catalog));
  expect(deleteButton('My fabric')).toBeNull();
  expect(host.querySelectorAll('article')).toHaveLength(2);
});
