import {
  MOCK_FOLDERS,
  MOCK_SEARCH_RESPONSE,
  type FolderInfo,
  type SearchResponse,
} from '../mocks/mockData';

export interface FoldersState {
  folders: FolderInfo[];
  total_files: number;
  last_updated: string | null;
  is_mock?: boolean;
}

function normalizeFoldersResponse(raw: unknown): FoldersState {
  const obj = raw as Partial<FoldersState>;
  const folders = Array.isArray(obj.folders) ? obj.folders : [];
  const total =
    typeof obj.total_files === 'number'
      ? obj.total_files
      : folders.reduce((sum, f) => sum + (f.files_count || 0), 0);
  const last = folders[0]?.last_indexed_at ?? null;

  return { folders, total_files: total, last_updated: last, is_mock: false };
}

export async function fetchFolders(): Promise<FoldersState> {
  try {
    const res = await fetch('/api/folders');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return normalizeFoldersResponse(data);
  } catch {
    const total = MOCK_FOLDERS.reduce((sum, f) => sum + f.files_count, 0);
    return {
      folders: MOCK_FOLDERS,
      total_files: total,
      last_updated: MOCK_FOLDERS[0]?.last_indexed_at ?? null,
      is_mock: true,
    };
  }
}

export async function pickFolder(): Promise<FoldersState> {
  const res = await fetch('/api/folders/pick', { method: 'POST' });
  if (!res.ok) {
    const errBody = await res.json().catch(() => null);
    throw new Error(errBody?.detail || `Ошибка выбора папки (HTTP ${res.status})`);
  }
  return fetchFolders();
}

export async function removeFolder(folderId: number): Promise<FoldersState> {
  const res = await fetch(`/api/folders/${folderId}`, {
    method: 'DELETE',
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => null);
    throw new Error(errBody?.detail || `Не удалось удалить папку (HTTP ${res.status})`);
  }
  return fetchFolders();
}

export async function rebuildIndex(): Promise<FoldersState> {
  const res = await fetch('/api/index/rebuild', { method: 'POST' });
  if (!res.ok) {
    throw new Error(`Ошибка индексации (HTTP ${res.status})`);
  }
  return fetchFolders();
}

export async function searchFiles(query: string): Promise<{ data: SearchResponse; isMock: boolean }> {
  const res = await fetch('/api/search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query }),
  });

  const text = await res.text();
  let json: unknown = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = null;
  }

  if (!res.ok && json && typeof json === 'object' && 'detail' in json) {
    throw new Error(String((json as { detail: unknown }).detail));
  }

  if (res.ok && json && typeof json === 'object' && 'results' in json) {
    return { data: json as SearchResponse, isMock: false };
  }

  await new Promise((r) => setTimeout(r, 1000));
  return { data: MOCK_SEARCH_RESPONSE, isMock: true };
}

export async function openFileInOS(path: string, mode: 'file' | 'folder'): Promise<boolean> {
  const res = await fetch('/api/files/open', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path, mode }),
  });

  const text = await res.text();
  if (!res.ok && !text) return false;
  if (!res.ok) {
    const errBody = text ? JSON.parse(text) : null;
    throw new Error(errBody?.detail || `Не удалось открыть объект (HTTP ${res.status})`);
  }
  return true;
}