export interface ParsedFilters {
  extensions?: string[];
  date_from?: string;
  date_to?: string;
  max_size_bytes?: number;
  keywords?: string[];
}

export interface SearchResultItem {
  name: string;
  path: string;
  extension: string;
  size_bytes: number;
  modified_at: string;
  snippet: string;
  match_reasons: string[];
}

export interface SearchResponse {
  parsed_filters: ParsedFilters;
  results: SearchResultItem[];
}

export interface FolderInfo {
  path: string;
  files_count: number;
  last_indexed: string;
}

export const MOCK_FOLDERS: FolderInfo[] = [
  {
    path: 'C:\\Users\\Demo\\Docs',
    files_count: 24,
    last_indexed: '2026-12-03T07:30:00',
  },
  {
    path: 'C:\\Users\\Demo\\Work\\Reports',
    files_count: 12,
    last_indexed: '2026-12-03T07:30:00',
  },
];

export const MOCK_SEARCH_RESPONSE: SearchResponse = {
  parsed_filters: {
    extensions: ['pdf', 'docx'],
    date_from: '2026-10-01',
    date_to: '2026-11-30',
    max_size_bytes: 5242880,
    keywords: ['договор', 'аренда'],
  },
  results: [
    {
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
    {
      name: 'act_priema_peredachi.docx',
      path: 'C:\\Users\\Demo\\Docs\\act_priema_peredachi.docx',
      extension: 'docx',
      size_bytes: 348160,
      modified_at: '2026-11-02T11:05:00',
      snippet: '...приложение к <mark>договору</mark> <mark>аренды</mark> нежилого фонда №14...',
      match_reasons: [
        'Тип файла: DOCX',
        'Изменен в заданный период',
        'Найдено в тексте: договор, аренда',
      ],
    },
  ],
};