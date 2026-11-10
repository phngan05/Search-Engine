export type Paper = {
  id: string; title: string; category: string; category_code: string[];
  published_date: string; updated_date: string; authors: string;
  first_author: string; summary: string; summary_word_count: number;
  score?: number | null; highlights?: Record<string, string[]>;
};
export type SearchResponse = {
  total: number; page: number; size: number; took_ms: number;
  engine_took_ms: number; mode: "demo" | "elasticsearch"; items: Paper[];
};
export type CategoryResponse = {
  total_papers: number; mode: "demo" | "elasticsearch";
  items: { code: string; name: string; count: number }[];
};
