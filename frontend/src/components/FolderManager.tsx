import { useState } from 'react';
import {
  FolderPlus,
  RefreshCw,
  Trash2,
  ArrowLeft,
  Folder,
  Database,
  Clock,
  AlertCircle,
  CheckCircle2,
} from 'lucide-react';
import {
  pickFolder,
  removeFolder,
  rebuildIndex,
  type FoldersState,
} from '../api/client';

interface FolderManagerProps {
  state: FoldersState;
  onUpdate: (newState: FoldersState) => void;
  onBack: () => void;
}

export function FolderManager({ state, onUpdate, onBack }: FolderManagerProps) {
  const [isPicking, setIsPicking] = useState(false);
  const [isIndexing, setIsIndexing] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const handlePickFolder = async () => {
    setError(null);
    setStatusMessage(null);
    setIsPicking(true);
    try {
      const updated = await pickFolder();
      onUpdate(updated);
      setStatusMessage('Папка добавлена в список отслеживания');
    } catch (err) {
      if (state.is_mock) {
        const fakePath = `C:\\Users\\Demo\\Folder_${state.folders.length + 1}`;
        const now = new Date().toISOString();
        const nextFolders = [
          ...state.folders,
          {
            id: Date.now(),
            path: fakePath,
            files_count: 8,
            last_indexed_at: now,
          },
        ];
        onUpdate({
          folders: nextFolders,
          total_files: state.total_files + 8,
          last_updated: now,
          is_mock: true,
        });
        setStatusMessage('Добавлена тестовая папка (режим мок-данных)');
      } else {
        setError(err instanceof Error ? err.message : 'Не удалось открыть диалог выбора папки');
      }
    } finally {
      setIsPicking(false);
    }
  };

  const handleRemoveFolder = async (folderId: number) => {
    setError(null);
    setStatusMessage(null);
    try {
      const updated = await removeFolder(folderId);
      onUpdate(updated);
    } catch (err) {
      if (state.is_mock) {
        const nextFolders = state.folders.filter((f) => f.id !== folderId);
        const total = nextFolders.reduce((s, f) => s + f.files_count, 0);
        onUpdate({
          ...state,
          folders: nextFolders,
          total_files: total,
        });
      } else {
        setError(err instanceof Error ? err.message : 'Не удалось удалить директорию');
      }
    }
  };

  const handleRebuild = async () => {
    setError(null);
    setStatusMessage(null);
    setIsIndexing(true);
    setProgress(15);

    const timer = setInterval(() => {
      setProgress((prev) => (prev < 88 ? prev + 12 : prev));
    }, 300);

    try {
      const updated = await rebuildIndex();
      clearInterval(timer);
      setProgress(100);
      onUpdate(updated);
      setStatusMessage('Индексация успешно завершена');
    } catch (err) {
      clearInterval(timer);
      if (state.is_mock) {
        setProgress(100);
        const now = new Date().toISOString();
        onUpdate({
          ...state,
          folders: state.folders.map((f) => ({ ...f, last_indexed_at: now })),
          last_updated: now,
        });
        setStatusMessage('Индекс обновлен (режим мок-данных)');
      } else {
        setProgress(0);
        setError(err instanceof Error ? err.message : 'Ошибка при переиндексации');
      }
    } finally {
      setTimeout(() => {
        setIsIndexing(false);
        setProgress(0);
      }, 600);
    }
  };

  return (
    <div className="flex flex-col">
      {/* Шапка раздела */}
      <div className="flex items-center justify-between px-4 py-3.5 border-b border-zinc-800">
        <div className="flex items-center gap-2.5">
          <button
            onClick={onBack}
            className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 transition"
            title="Вернуться к поиску (Esc)"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <h2 className="text-sm font-medium text-zinc-100">Управление папками и индексом</h2>
            <p className="text-[11px] text-zinc-500">
              {state.is_mock ? 'Локальный мок-режим (бэкенд не подключен)' : 'Подключено к локальному API'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handlePickFolder}
            disabled={isPicking || isIndexing}
            className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 disabled:opacity-50 text-zinc-100 transition cursor-pointer"
          >
            <FolderPlus className="w-3.5 h-3.5 text-blue-400" />
            {isPicking ? 'Выбор...' : 'Добавить папку'}
          </button>

          <button
            onClick={handleRebuild}
            disabled={isIndexing || state.folders.length === 0}
            className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-medium transition cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isIndexing ? 'animate-spin' : ''}`} />
            {isIndexing ? 'Индексация...' : 'Переиндексировать'}
          </button>
        </div>
      </div>

      {/* Статистика базы */}
      <div className="grid grid-cols-2 gap-3 px-4 py-3 bg-zinc-900/50 border-b border-zinc-800/80">
        <div className="flex items-center gap-2.5 bg-zinc-950/60 border border-zinc-800/80 rounded-xl px-3 py-2">
          <Database className="w-4 h-4 text-blue-400 shrink-0" />
          <div>
            <div className="text-[11px] text-zinc-500">Файлов в индексе</div>
            <div className="text-sm font-semibold text-zinc-100">{state.total_files}</div>
          </div>
        </div>

        <div className="flex items-center gap-2.5 bg-zinc-950/60 border border-zinc-800/80 rounded-xl px-3 py-2">
          <Clock className="w-4 h-4 text-emerald-400 shrink-0" />
          <div>
            <div className="text-[11px] text-zinc-500">Последнее обновление</div>
            <div className="text-sm font-semibold text-zinc-100">
              {state.last_updated
                ? new Date(state.last_updated).toLocaleString('ru-RU', {
                    day: '2-digit',
                    month: '2-digit',
                    hour: '2-digit',
                    minute: '2-digit',
                  })
                : 'Не выполнялось'}
            </div>
          </div>
        </div>
      </div>

      {/* Прогресс-бар индексации */}
      {isIndexing && (
        <div className="px-4 py-2.5 bg-blue-950/30 border-b border-blue-900/40">
          <div className="flex justify-between text-[11px] text-blue-300 mb-1">
            <span>Сканирование директорий и обновление FTS5-индекса...</span>
            <span>{progress}%</span>
          </div>
          <div className="w-full h-1.5 bg-zinc-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-blue-500 transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {/* Уведомления об ошибках или успехе */}
      {error && (
        <div className="mx-4 mt-3 px-3 py-2 rounded-lg bg-red-500/10 border border-red-500/30 flex items-center gap-2 text-xs text-red-300">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {statusMessage && !error && (
        <div className="mx-4 mt-3 px-3 py-2 rounded-lg bg-emerald-500/10 border border-emerald-500/30 flex items-center gap-2 text-xs text-emerald-300">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{statusMessage}</span>
        </div>
      )}

      {/* Список отслеживаемых папок */}
      <div className="max-h-72 overflow-y-auto divide-y divide-zinc-800/60 mt-1">
        {state.folders.length === 0 ? (
          <div className="py-10 text-center text-xs text-zinc-500">
            Нет отслеживаемых папок. Нажмите «Добавить папку», чтобы начать.
          </div>
        ) : (
          state.folders.map((folder) => (
            <div
              key={folder.id}
              className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-zinc-800/30 transition"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <Folder className="w-4 h-4 text-amber-400 shrink-0" />
                <div className="truncate">
                  <div className="text-xs font-medium text-zinc-200 truncate">{folder.path}</div>
                  <div className="text-[11px] text-zinc-500">
                    Файлов: {folder.files_count} • Обновлено:{' '}
                    {folder.last_indexed_at
                      ? new Date(folder.last_indexed_at).toLocaleDateString('ru-RU')
                      : 'не индексировалась'}
                  </div>
                </div>
              </div>

              <button
                onClick={() => handleRemoveFolder(folder.id)}
                title="Удалить папку из индекса"
                className="p-1.5 rounded-lg text-zinc-500 hover:text-red-400 hover:bg-zinc-800 transition cursor-pointer shrink-0"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))
        )}
      </div>
    </div>
  );
}