import { MOCK_FOLDERS, type FolderInfo } from '../mocks/mockData';

export interface FoldersState {
  folders: FolderInfo[];
  total_files: number;
  last_updated: string | null;
  is_mock?: boolean;
}

function normalizeFoldersResponse(raw: unknown): FoldersState {
  if (Array.isArray(raw)) {
    const folders = raw as FolderInfo[];
    const total = folders.reduce((sum, f) => sum + (f.files_count || 0), 0);
    const last = folders[0]?.last_indexed ?? null;
    return { folders, total_files: total, last_updated: last, is_mock: false };
  }

  const obj = raw as Partial<FoldersState>;
  const folders = Array.isArray(obj.folders) ? obj.folders : [];
  const total =
    typeof obj.total_files === 'number'
      ? obj.total_files
      : folders.reduce((sum, f) => sum + (f.files_count || 0), 0);
  const last = obj.last_updated ?? folders[0]?.last_indexed ?? null;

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
      last_updated: MOCK_FOLDERS[0]?.last_indexed ?? null,
      is_mock: true,
    };
  }
}

export async function pickFolder(): Promise<FoldersState> {
  const res = await fetch('/api/folders/pick', { method: 'POST' });
  if (!res.ok) {
    throw new Error(`Ошибка выбора папки (HTTP ${res.status})`);
  }
  // После выбора папки заново запрашиваем актуальный список и статистику
  return fetchFolders();
}

export async function removeFolder(path: string): Promise<FoldersState> {
  const res = await fetch(`/api/folders?path=${encodeURIComponent(path)}`, {
    method: 'DELETE',
  });
  if (!res.ok) {
    throw new Error(`Не удалось удалить папку (HTTP ${res.status})`);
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