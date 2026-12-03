import { useState, useEffect, useRef } from 'react';
import {
  Search,
  FileText,
  FolderOpen,
  ExternalLink,
  Loader2,
  Sparkles,
  FolderCog,
} from 'lucide-react';
import { MOCK_SEARCH_RESPONSE, type SearchResponse } from './mocks/mockData';
import { fetchFolders, type FoldersState } from './api/client';
import { FolderManager } from './components/FolderManager';

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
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
  const [data, setData] = useState<SearchResponse | null>(null);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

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
    setSelectedIndex(0);

    setTimeout(() => {
      setData(MOCK_SEARCH_RESPONSE);
      setLoading(false);
    }, 1000);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      if (data && data.results.length > 0 && !loading && e.ctrlKey) {
        alert(`Открытие файла: ${data.results[selectedIndex].path}`);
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

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex items-start justify-center pt-16 px-4 select-none">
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
                placeholder="Например: найди pdf договор аренды за осень..."
                className="w-full bg-transparent text-base text-zinc-100 placeholder-zinc-500 focus:outline-none"
              />
              <button
                onClick={() => setView('folders')}
                title="Управление папками и индексом"
                className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs text-zinc-300 bg-zinc-800/80 hover:bg-zinc-700 transition cursor-pointer shrink-0"
              >
                <FolderCog className="w-4 h-4 text-blue-400" />
                <span>Папки ({foldersState.folders.length})</span>
              </button>
            </div>

            {/* Чипсы распарсенных фильтров LLM */}
            {data && !loading && (
              <div className="px-4 py-2.5 bg-zinc-900/60 border-b border-zinc-800/80 flex flex-wrap items-center gap-2 text-xs">
                <span className="flex items-center gap-1 text-blue-400 font-medium mr-1">
                  <Sparkles className="w-3.5 h-3.5" /> Фильтры AI:
                </span>
                {data.parsed_filters.extensions?.length && (
                  <span className="px-2 py-0.5 rounded-md bg-blue-500/15 text-blue-300 border border-blue-500/30">
                    Тип: {data.parsed_filters.extensions.join(', ').toUpperCase()}
                  </span>
                )}
                {(data.parsed_filters.date_from || data.parsed_filters.date_to) && (
                  <span className="px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    Дата: {data.parsed_filters.date_from ?? '...'} — {data.parsed_filters.date_to ?? '...'}
                  </span>
                )}
                {data.parsed_filters.keywords?.length && (
                  <span className="px-2 py-0.5 rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    Слова: {data.parsed_filters.keywords.join(', ')}
                  </span>
                )}
              </div>
            )}

            {/* Лента результатов */}
            {data && !loading && (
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
                          <FileText className="w-5 h-5 text-blue-400 shrink-0" />
                          <div className="truncate">
                            <div className="font-medium text-sm text-zinc-100 truncate">{item.name}</div>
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
                              alert(`POST /api/files/open -> file: ${item.path}`);
                            }}
                            className="flex items-center gap-1 text-xs px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-200 transition"
                          >
                            <ExternalLink className="w-3.5 h-3.5" /> Открыть
                          </button>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              alert(`POST /api/files/open -> folder: ${item.path}`);
                            }}
                            className="flex items-center gap-1 text-xs px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-200 transition"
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