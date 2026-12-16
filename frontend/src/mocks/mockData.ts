export interface ParsedFilters {
  extensions?: string[];
  date_from?: string | null;
  date_to?: string | null;
  min_size_bytes?: number | null;
  max_size_bytes?: number | null;
  keywords?: string[];
}

export interface SearchResultItem {
  id?: number;
  name: string;
  path: string;
  extension: string;
  size_bytes: number;
  modified_at: string;
  snippet: string;
  match_reasons: string[];
}

export interface SearchResponse {
  query?: string;
  fallback_used?: boolean;
  parsed_filters: ParsedFilters;
  results: SearchResultItem[];
}

export interface FolderInfo {
  id: number;
  path: string;
  files_count: number;
  last_indexed_at: string | null;
}

export const MOCK_FOLDERS: FolderInfo[] = [
  {
    id: 1,
    path: 'C:\\Users\\Demo\\Docs',
    files_count: 24,
    last_indexed_at: '2026-12-03T07:30:00',
  },
  {
    id: 2,
    path: 'C:\\Users\\Demo\\Work\\Reports',
    files_count: 12,
    last_indexed_at: '2026-12-03T07:30:00',
  },
];

export const MOCK_SEARCH_RESPONSE: SearchResponse = {
  fallback_used: false,
  parsed_filters: {
    extensions: ['pdf', 'docx'],
    date_from: '2026-10-01',
    date_to: '2026-11-30',
    max_size_bytes: 5242880,
    keywords: ['договор', 'аренда'],
  },
  results: [
    {
      id: 1,
      name: 'dogovor_arendy_2026.pdf',
      path: 'C:\\Users\\Demo\\Docs\\dogovor_arendy_2026.pdf',
      extension: 'pdf',
      size_bytes: 1420500,
      modified_at: '2026-10-18T14:20:00',
      snippet: '...настоящий <mark>договор</mark> <mark>аренды</mark> помещения заключен сроком на 11 месяцев...',
      match_reasons: [
        'Тип файла: PDF',
        'Изменен в заданный период',
        'Найдено в тексте: договор, аренда',
      ],
    },
  ],
};