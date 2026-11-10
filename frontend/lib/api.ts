export async function api<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/${path}`, { signal, cache: "no-store" });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error?.message || "Không thể kết nối thư viện. Vui lòng thử lại.");
  return body as T;
}
export function paperUrl(id: string) { return `/papers/${encodeURIComponent(id)}`; }
export function arxivPaperUrl(id: string): string | null {
  // Keep dataset IDs intact, but resolve Kaggle's abs-/legacy-prefix export to arXiv URLs.
  const canonical = id.startsWith("abs-") ? id.slice(4) : id.replace(/^([a-z-]+(?:\.[A-Z]{2})?)-(\d{7}(?:v\d+)?)$/, "$1/$2");
  return /^(\d{4}\.\d{4,5}(v\d+)?|[a-z-]+(\.[A-Z]{2})?\/\d{7}(v\d+)?)$/.test(canonical) ? `https://arxiv.org/abs/${canonical}` : null;
}
export function formatDate(date: string) {
  return new Intl.DateTimeFormat("vi-VN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(date));
}
