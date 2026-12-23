import { useState, useEffect, useRef } from 'react';
import {
  Search,
  FileText,
  FileCode2,
  FileSpreadsheet,
  FolderOpen,
  ExternalLink,
  Loader2,
  Sparkles,
  FolderCog,
  AlertTriangle,
  SearchX,
  RotateCcw,
  X,
} from 'lucide-react';
import type { SearchResponse } from './mocks/mockData';
import {
  fetchFolders,
  searchFiles,
  openFileInOS,
  type FoldersState,
} from './api/client';
import { FolderManager } from './components/FolderManager';

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
}

function FileTypeIcon({ extension }: { extension: string }) {
  const ext = extension.toLowerCase().replace('.', '');
  if (ext === 'pdf') {
    return <FileText className="w-5 h-5 text-rose-400 shrink-0" />;
  }
  if (ext === 'docx' || ext === 'doc') {
    return <FileSpreadsheet className="w-5 h-5 text-blue-400 shrink-0" />;
  }
  return <FileCode2 className="w-5 h-5 text-emerald-400 shrink-0" />;
}

export default function App() {
  const [view, setView] = useState<'search' | 'folders'>('search');
  const [foldersState, setFoldersState] = useState<FoldersState>({
    folders: [],
    total_files: 0,
    last_updated: null,
    is_mock: true,
  });

  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [toast, setToast] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => {
      setToast((prev) => (prev === msg ? null : prev));
    }, 3000);
  };

  useEffect(() => {
    fetchFolders().then(setFoldersState);
  }, []);

  useEffect(() => {
    if (view === 'search') {
      inputRef.current?.focus();
    }
  }, [view]);

  useEffect(() => {
    const onGlobalKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && view === 'folders') {
        setView('search');
      }
    };
    window.addEventListener('keydown', onGlobalKeyDown);
    return () => window.removeEventListener('keydown', onGlobalKeyDown);
  }, [view]);

  const handleSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setSearchError(null);
    setSelectedIndex(0);

    try {
      const { data: responseData } = await searchFiles(query.trim());
      setData(responseData);
    } catch (err) {
      setData(null);
      setSearchError(
        err instanceof Error ? err.message : 'Произошла ошибка при обращении к сервису поиска'
      );
    } finally {
      setLoading(false);
    }
  };

  const handleOpen = async (path: string, mode: 'file' | 'folder') => {
    try {
      const connected = await openFileInOS(path, mode);
      if (connected) {
        showToast(mode === 'file' ? 'Файл открыт в системе' : 'Папка открыта в проводнике');
      } else {
        showToast(`[Мок] POST /api/files/open (${mode}): ${path}`);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Не удалось открыть путь');
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      if (data && data.results.length > 0 && !loading && e.ctrlKey) {
        handleOpen(data.results[selectedIndex].path, 'file');
      } else {
        handleSearch();
      }
    } else if (e.key === 'ArrowDown' && data?.results.length) {
      e.preventDefault();
      setSelectedIndex((prev) => (prev + 1) % data.results.length);
    } else if (e.key === 'ArrowUp' && data?.results.length) {
      e.preventDefault();
      setSelectedIndex((prev) => (prev - 1 + data.results.length) % data.results.length);
    }
  };

  const hasFilters =
    data &&
    Boolean(
      data.parsed_filters.extensions?.length ||
        data.parsed_filters.date_from ||
        data.parsed_filters.date_to ||
        data.parsed_filters.min_size_bytes != null ||
        data.parsed_filters.max_size_bytes != null ||
        data.parsed_filters.keywords?.length
    );

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex items-start justify-center p-3 sm:pt-10 select-none">
      <div className="w-full max-w-2xl bg-zinc-900/90 backdrop-blur-xl border border-zinc-800 rounded-2xl shadow-2xl overflow-hidden">
        {view === 'folders' ? (
          <FolderManager
            state={foldersState}
            onUpdate={setFoldersState}
            onBack={() => setView('search')}
          />
        ) : (
          <>
            {/* Строка поиска */}
            <div className="flex items-center px-4 py-3.5 border-b border-zinc-800 gap-3">
              {loading ? (
                <Loader2 className="w-5 h-5 text-blue-400 animate-spin shrink-0" />
              ) : (
                <Search className="w-5 h-5 text-zinc-400 shrink-0" />
              )}
              <input
                ref={inputRef}
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Например: найди pdf договор аренды за осень до 5 мб..."
                className="w-full bg-transparent text-base text-zinc-100 placeholder-zinc-500 focus:outline-none"
              />
              {query && !loading && (
                <button
                  onClick={() => {
                    setQuery('');
                    setData(null);
                    setSearchError(null);
                    inputRef.current?.focus();
                  }}
                  title="Очистить запрос"
                  className="p-1 rounded-md text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800 transition cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
              <button
                onClick={() => setView('folders')}
                title="Управление папками и индексом"
                className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs text-zinc-300 bg-zinc-800/80 hover:bg-zinc-700 transition cursor-pointer shrink-0"
              >
                <FolderCog className="w-4 h-4 text-blue-400" />
                <span>Папки ({foldersState.folders.length})</span>
              </button>
            </div>

            {/* Состояние загрузки (LLM 1–3 сек) */}
            {loading && (
              <div className="px-4 py-10 flex flex-col items-center justify-center text-center gap-2.5">
                <Loader2 className="w-6 h-6 text-blue-400 animate-spin" />
                <div className="text-sm font-medium text-zinc-200">
                  Нейросеть разбирает запрос...
                </div>
                <div className="text-xs text-zinc-500">
                  Извлекаем типы файлов, даты и ключевые слова для поиска по SQLite
                </div>
              </div>
            )}

            {/* Состояние ошибки API */}
            {searchError && !loading && (
              <div className="p-5">
                <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/30 flex items-start justify-between gap-3">
                  <div className="flex items-start gap-2.5">
                    <AlertTriangle className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
                    <div>
                      <div className="text-sm font-medium text-red-200">Ошибка поиска</div>
                      <div className="text-xs text-red-300/90 mt-1">{searchError}</div>
                    </div>
                  </div>
                  <button
                    onClick={handleSearch}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-500/20 hover:bg-red-500/30 text-red-200 text-xs font-medium transition cursor-pointer shrink-0"
                  >
                    <RotateCcw className="w-3.5 h-3.5" /> Повторить
                  </button>
                </div>
              </div>
            )}

            {/* Плашка резервного поиска (без AI) */}
            {data && !loading && data.fallback_used && (
              <div className="px-4 py-2 bg-amber-500/10 border-b border-amber-500/25 flex items-center gap-2 text-xs text-amber-300">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                <span>
                  Обычный поиск без AI (LLM недоступен или ключ API не задан — применены базовые фильтры по словам)
                </span>
              </div>
            )}

            {/* Чипсы распарсенных фильтров LLM */}
            {data && !loading && hasFilters && (
              <div className="px-4 py-2.5 bg-zinc-900/60 border-b border-zinc-800/80 flex flex-wrap items-center gap-2 text-xs">
                <span className="flex items-center gap-1 text-blue-400 font-medium mr-1">
                  <Sparkles className="w-3.5 h-3.5" /> Фильтры AI:
                </span>
                {data.parsed_filters.extensions && data.parsed_filters.extensions.length > 0 && (
                  <span className="px-2 py-0.5 rounded-md bg-blue-500/15 text-blue-300 border border-blue-500/30">
                    Тип: {data.parsed_filters.extensions.join(', ').toUpperCase()}
                  </span>
                )}
                {(data.parsed_filters.date_from || data.parsed_filters.date_to) && (
                  <span className="px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    Дата: {data.parsed_filters.date_from ?? '...'} — {data.parsed_filters.date_to ?? '...'}
                  </span>
                )}
                {typeof data.parsed_filters.min_size_bytes === 'number' && (
                  <span className="px-2 py-0.5 rounded-md bg-purple-500/15 text-purple-300 border border-purple-500/30">
                    Размер: от {formatBytes(data.parsed_filters.min_size_bytes)}
                  </span>
                )}
                {typeof data.parsed_filters.max_size_bytes === 'number' && (
                  <span className="px-2 py-0.5 rounded-md bg-purple-500/15 text-purple-300 border border-purple-500/30">
                    Размер: до {formatBytes(data.parsed_filters.max_size_bytes)}
                  </span>
                )}
                {data.parsed_filters.keywords && data.parsed_filters.keywords.length > 0 && (
                  <span className="px-2 py-0.5 rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    Слова: {data.parsed_filters.keywords.join(', ')}
                  </span>
                )}
              </div>
            )}

            {/* Пустая выдача */}
            {data && !loading && data.results.length === 0 && (
              <div className="px-4 py-10 flex flex-col items-center justify-center text-center gap-2">
                <SearchX className="w-8 h-8 text-zinc-600" />
                <div className="text-sm font-medium text-zinc-300">Ничего не найдено</div>
                <div className="text-xs text-zinc-500 max-w-sm">
                  Попробуйте смягчить условия по дате, убрать ограничение по формату или проверить список проиндексированных папок.
                </div>
              </div>
            )}

            {/* Лента результатов */}
            {data && !loading && data.results.length > 0 && (
              <div className="max-h-96 overflow-y-auto divide-y divide-zinc-800/60">
                {data.results.map((item, idx) => {
                  const isSelected = idx === selectedIndex;
                  return (
                    <div
                      key={item.path}
                      onClick={() => setSelectedIndex(idx)}
                      className={`p-4 transition cursor-pointer ${
                        isSelected ? 'bg-blue-600/15' : 'hover:bg-zinc-800/40'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-2.5 min-w-0">
                          <FileTypeIcon extension={item.extension} />
                          <div className="truncate">
                            <div className="font-medium text-sm text-zinc-100 truncate">
                              {item.name}
                            </div>
                            <div className="text-xs text-zinc-500 truncate">{item.path}</div>
                          </div>
                        </div>
                        <div className="text-xs text-zinc-400 shrink-0 text-right">
                          <div>{formatBytes(item.size_bytes)}</div>
                          <div>{new Date(item.modified_at).toLocaleDateString('ru-RU')}</div>
                        </div>
                      </div>

                      <p
                        className="mt-2 text-xs text-zinc-300 leading-relaxed bg-zinc-950/60 p-2 rounded-lg border border-zinc-800/80"
                        dangerouslySetInnerHTML={{ __html: item.snippet }}
                      />

                      <div className="mt-2.5 flex items-center justify-between gap-2 flex-wrap">
                        <div className="flex flex-wrap gap-1.5">
                          {item.match_reasons.map((reason) => (
                            <span
                              key={reason}
                              className="text-[11px] px-2 py-0.5 rounded bg-zinc-800 text-zinc-300"
                            >
                              {reason}
                            </span>
                          ))}
                        </div>
                        <div className="flex items-center gap-1.5">
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleOpen(item.path, 'file');
                            }}
                            className="flex items-center gap-1 text-xs px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-200 transition cursor-pointer"
                          >
                            <ExternalLink className="w-3.5 h-3.5" /> Открыть
                          </button>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleOpen(item.path, 'folder');
                            }}
                            className="flex items-center gap-1 text-xs px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-200 transition cursor-pointer"
                          >
                            <FolderOpen className="w-3.5 h-3.5" /> В папке
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </>
        )}

        {/* Уведомление об открытии файла */}
        {toast && (
          <div className="px-4 py-2 bg-blue-600/20 border-t border-blue-500/30 text-xs text-blue-200 truncate">
            {toast}
          </div>
        )}

        {/* Подсказка и статус индекса внизу */}
        <div className="px-4 py-2 bg-zinc-950/80 border-t border-zinc-800/80 flex justify-between items-center text-[11px] text-zinc-500">
          <span>
            {view === 'folders'
              ? 'Esc — вернуться к поиску'
              : 'Enter — поиск • ↑↓ — навигация • Ctrl+Enter — открыть'}
          </span>
          <span>В индексе: {foldersState.total_files} файлов</span>
        </div>
      </div>
    </div>
  );
}