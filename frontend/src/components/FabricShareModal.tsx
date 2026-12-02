import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { UserPlusIcon, XMarkIcon } from '@heroicons/react/24/outline';
import { apiRequest } from '../utils/api';

type ShareRole = 'viewer' | 'analyst';

interface PlatformUser {
  id: string;
  username: string;
  display_name: string;
  role?: string;
  is_active?: boolean;
}

interface AccessGrant {
  user_id: string;
  role: string;
  username?: string | null;
  display_name?: string | null;
  is_active?: boolean | null;
}

interface FabricShareModalProps {
  fabricId: string;
  fabricName: string;
  onClose: () => void;
}

const FabricShareModal: React.FC<FabricShareModalProps> = ({ fabricId, fabricName, onClose }) => {
  const [users, setUsers] = useState<PlatformUser[]>([]);
  const [grants, setGrants] = useState<AccessGrant[]>([]);
  const [ownerId, setOwnerId] = useState<string | null>(null);
  const [selectedUserId, setSelectedUserId] = useState('');
  const [role, setRole] = useState<ShareRole>('viewer');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [usersRes, accessRes] = await Promise.all([
        apiRequest('/api/v1/users'),
        apiRequest(`/api/v1/knowledge/${encodeURIComponent(fabricId)}/access`),
      ]);
      const usersJson = await usersRes.json();
      const accessJson = await accessRes.json();
      if (!usersRes.ok) {
        throw new Error(usersJson?.detail || usersJson?.message || 'Could not load users');
      }
      if (!accessRes.ok) {
        throw new Error(accessJson?.detail || accessJson?.message || 'Could not load fabric access');
      }
      const list = (usersJson?.data?.users || []) as PlatformUser[];
      setUsers(list.filter((u) => u.is_active !== false));
      setGrants((accessJson?.data?.grants || []) as AccessGrant[]);
      setOwnerId(accessJson?.data?.owner_id || null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load share data');
    } finally {
      setLoading(false);
    }
  }, [fabricId]);

  useEffect(() => {
    void load();
  }, [load]);

  const grantedIds = useMemo(() => new Set(grants.map((g) => g.user_id)), [grants]);

  const shareableUsers = useMemo(
    () => users.filter((u) => u.id !== ownerId && !grantedIds.has(u.id)),
    [users, ownerId, grantedIds],
  );

  const grantAccess = async () => {
    if (!selectedUserId) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiRequest(`/api/v1/knowledge/${encodeURIComponent(fabricId)}/access`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: selectedUserId, role }),
      });
      const json = await res.json();
      if (!res.ok) {
        throw new Error(json?.detail || json?.message || 'Could not grant access');
      }
      setGrants((json?.data?.grants || []) as AccessGrant[]);
      setOwnerId(json?.data?.owner_id || ownerId);
      setSelectedUserId('');
      setNotice('Fabric shared successfully');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Share failed');
    } finally {
      setSaving(false);
    }
  };

  const revokeAccess = async (userId: string) => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiRequest(
        `/api/v1/knowledge/${encodeURIComponent(fabricId)}/access/${encodeURIComponent(userId)}`,
        { method: 'DELETE' },
      );
      const json = await res.json();
      if (!res.ok) {
        throw new Error(json?.detail || json?.message || 'Could not revoke access');
      }
      setGrants((json?.data?.grants || []) as AccessGrant[]);
      setNotice('Access revoked');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Revoke failed');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 px-4">
      <div className="w-full max-w-lg rounded-2xl border border-[rgba(148,163,184,0.28)] bg-[#10141d] p-6 shadow-[0_30px_90px_rgba(0,0,0,0.7)]">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-[11px] uppercase tracking-[0.18em] text-[#8b9cb0]">Admin share</p>
            <h2 className="mt-1 text-lg font-semibold text-[#e8edf4]">Make fabric available</h2>
            <p className="mt-1 text-sm text-[#8b9cb0] truncate" title={fabricName}>
              {fabricName}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full border border-[rgba(148,163,184,0.25)] p-1.5 text-[#8b9cb0] hover:text-[#e8edf4]"
          >
            <XMarkIcon className="h-4 w-4" />
          </button>
        </div>

        <p className="mt-4 text-[12px] leading-relaxed text-[#cbd5e1]">
          Share fabrics you created with any registered platform user. They will see it in Fabrics and can query it.
        </p>

        {loading ? (
          <p className="mt-6 text-sm text-[#8b9cb0]">Loading users…</p>
        ) : (
          <>
            <div className="mt-5 space-y-3 rounded-xl border border-[rgba(148,163,184,0.2)] bg-[#141a24] p-4">
              <label className="block text-xs uppercase tracking-[0.14em] text-[#8b9cb0]">Add user</label>
              <select
                value={selectedUserId}
                onChange={(e) => setSelectedUserId(e.target.value)}
                className="w-full rounded-lg border border-[rgba(148,163,184,0.25)] bg-[#0b0f16] px-3 py-2 text-sm text-[#e8edf4]"
              >
                <option value="">Select a registered user…</option>
                {shareableUsers.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.display_name || u.username} ({u.username}){u.role === 'admin' ? ' · admin' : ''}
                  </option>
                ))}
              </select>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value as ShareRole)}
                  className="rounded-lg border border-[rgba(148,163,184,0.25)] bg-[#0b0f16] px-3 py-2 text-sm text-[#e8edf4]"
                >
                  <option value="viewer">Viewer — query only</option>
                  <option value="analyst">Analyst — query + export</option>
                </select>
                <button
                  type="button"
                  disabled={!selectedUserId || saving}
                  onClick={() => void grantAccess()}
                  className="inline-flex items-center gap-1.5 rounded-full bg-[#f5f5f7] px-3.5 py-2 text-[13px] font-medium text-[#111113] disabled:opacity-40"
                >
                  <UserPlusIcon className="h-4 w-4" />
                  Share
                </button>
              </div>
              {shareableUsers.length === 0 && (
                <p className="text-[12px] text-[#8b9cb0]">All active users already have access, or none are registered yet.</p>
              )}
            </div>

            <div className="mt-5">
              <p className="text-xs uppercase tracking-[0.14em] text-[#8b9cb0]">Current access</p>
              <ul className="mt-2 max-h-56 space-y-2 overflow-y-auto">
                {grants.map((g) => {
                  const isOwner = g.user_id === ownerId || g.role === 'owner';
                  return (
                    <li
                      key={`${g.user_id}-${g.role}`}
                      className="flex items-center justify-between gap-3 rounded-xl border border-[rgba(148,163,184,0.16)] bg-[#141a24] px-3 py-2"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm text-[#e8edf4]">
                          {g.display_name || g.username || g.user_id}
                        </p>
                        <p className="text-[11px] text-[#8b9cb0]">
                          {g.username || g.user_id} · {g.role}
                          {isOwner ? ' · owner' : ''}
                        </p>
                      </div>
                      {!isOwner && (
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => void revokeAccess(g.user_id)}
                          className="shrink-0 rounded-full border border-[rgba(240,137,132,0.35)] px-2.5 py-1 text-[11px] text-[#f08984] hover:bg-[rgba(240,137,132,0.1)] disabled:opacity-40"
                        >
                          Revoke
                        </button>
                      )}
                    </li>
                  );
                })}
                {grants.length === 0 && (
                  <li className="text-sm text-[#8b9cb0]">No grants yet — you are the only viewer.</li>
                )}
              </ul>
            </div>
          </>
        )}

        {error && <p className="mt-4 text-sm text-[#f08984]">{error}</p>}
        {notice && <p className="mt-4 text-sm text-[#3ecf9b]">{notice}</p>}
      </div>
    </div>
  );
};

export default FabricShareModal;
