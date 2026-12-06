"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import type { CategoryResponse, Paper, SearchResponse } from "@/lib/types";
import Brand from "./Brand";
import Icon from "./Icon";
import PaperCard from "./PaperCard";
import SearchBar from "./SearchBar";

const STORAGE_KEY = "paper-atlas:library:v1";
const filterNames: Record<string, string> = {
  date_from: "Từ ngày",
  date_to: "Đến ngày",
  min_words: "Từ tối thiểu",
  max_words: "Từ tối đa",
};

export default function SearchWorkspace() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const serialized = searchParams.toString();
  const q = searchParams.get("q") || "";
  const collection = searchParams.get("view") === "saved";
  const page = Math.max(1, Number(searchParams.get("page")) || 1);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [categories, setCategories] = useState<CategoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState<Paper[]>([]);
  const [notice, setNotice] = useState("");
  const [filterOpen, setFilterOpen] = useState(false);
  const [retry, setRetry] = useState(0);
  const [categoryError, setCategoryError] = useState(false);
  const [categoryQuery, setCategoryQuery] = useState("");
  const [showAllCategories, setShowAllCategories] = useState(false);
  const filtersRef = useRef<HTMLElement>(null);
  const selected = searchParams.getAll("category_code");
  const activeFilters = [
    "category_code",
    "date_from",
    "date_to",
    "min_words",
    "max_words",
    "fuzzy",
  ].reduce((n, key) => n + searchParams.getAll(key).length, 0);

  function update(changes: Record<string, string | string[] | null>) {
    const next = new URLSearchParams(serialized);
    next.delete("page");
    for (const [key, value] of Object.entries(changes)) {
      next.delete(key);
      for (const entry of Array.isArray(value) ? value : value ? [value] : [])
        next.append(key, entry);
    }
    router.push(`/?${next.toString()}`, { scroll: false });
  }

  function search(value: string) {
    update({ q: value.trim(), view: null });
  }

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setLoading(true);
      setError("");
      const params = new URLSearchParams(serialized);
      params.delete("view");
      params.set("size", "6");
      try {
        const result = await api<SearchResponse>(
          `search?${params}`,
          controller.signal,
        );
        if (!controller.signal.aborted) setData(result);
      } catch (e) {
        if (!controller.signal.aborted)
          setError(e instanceof Error ? e.message : "Không thể tìm kiếm.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [serialized, retry]);

  useEffect(() => {
    const controller = new AbortController();
    api<CategoryResponse>("categories", controller.signal)
      .then((result) => {
        setCategories(result);
        setCategoryError(false);
      })
      .catch(() => {
        if (!controller.signal.aborted) setCategoryError(true);
      });
    return () => controller.abort();
  }, [retry]);

  useEffect(() => {
    const timer = setTimeout(() => {
      try {
        const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
        if (Array.isArray(stored))
          setSaved(
            stored.filter(
              (p) =>
                p &&
                typeof p.id === "string" &&
                typeof p.title === "string" &&
                typeof p.summary === "string" &&
                typeof p.authors === "string" &&
                Array.isArray(p.category_code) &&
                typeof p.published_date === "string" &&
                !Number.isNaN(Date.parse(p.published_date)),
            ),
          );
      } catch {
        setNotice("Không thể đọc danh sách đã lưu trên trình duyệt này.");
      }
    }, 0);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 4000);
    return () => clearTimeout(timer);
  }, [notice]);

  useEffect(() => {
    if (filterOpen)
      filtersRef.current?.scrollIntoView({
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "instant"
          : "smooth",
        block: "start",
      });
  }, [filterOpen]);

  function toggleSave(paper: Paper) {
    const exists = saved.some((p) => p.id === paper.id);
    const next = exists
      ? saved.filter((p) => p.id !== paper.id)
      : [...saved, { ...paper, highlights: {} }];
    setSaved(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      setNotice(exists ? "Đã bỏ lưu bài báo." : "Đã lưu vào thư viện của bạn.");
    } catch {
      setNotice(
        "Đã lưu trong phiên này. Trình duyệt không cho phép lưu lâu dài.",
      );
    }
  }

  const items = collection ? saved : data?.items || [];
  const total = collection ? saved.length : data?.total || 0;
  const pages = Math.min(Math.ceil(total / 6), Math.floor(10000 / 6));
  const mode = data?.mode || categories?.mode;
  const categoryItems = (categories?.items || []).filter((category) =>
    `${category.code} ${category.name}`.toLocaleLowerCase("vi").includes(categoryQuery.trim().toLocaleLowerCase("vi")),
  );
  const visibleCategories = categoryQuery.trim() || showAllCategories
    ? categoryItems
    : categoryItems.slice(0, 10);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#results">
        Đến kết quả tìm kiếm
      </a>
      <aside className="navigation">
        <Brand />
        <div className="nav-section-label">KHÔNG GIAN CỦA BẠN</div>
        <nav aria-label="Điều hướng chính">
          <Link
            className={`nav-item ${!collection ? "active" : ""}`}
            href="/"
            aria-label="Khám phá"
          >
            <Icon name="compass" />
            Khám phá
            <Icon name="chevron" size={14} />
          </Link>
          <Link
            className={`nav-item ${collection ? "active" : ""}`}
            href="/?view=saved"
            aria-label="Bài đã lưu"
          >
            <Icon name="bookmark" />
            Bài đã lưu<span className="nav-count">{saved.length}</span>
          </Link>
        </nav>
        <div className="sidebar-note">
          <h3>
            <Icon name="spark" size={16}/>
            <span> Ý tưởng lớn bắt đầu từ sự tò mò.</span>
          </h3>
          <p>Giữ lại những nghiên cứu thú vị cho hành trình tiếp theo.</p>
          <Link href="/guide">
            Tìm hiểu Paper Atlas <Icon name="arrow" size={15} />
          </Link>
        </div>
        <div className="nav-bottom">
          <Link href="/guide">
            <Icon name="help" size={17} />
            Hướng dẫn tìm kiếm
          </Link>
          <span>ĐƯỢC XÂY DỰNG CHO SỰ KHÁM PHÁ</span>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <span>
            <Icon name={collection ? "bookmark" : "compass"} size={17} />
            <span>Thư viện nghiên cứu</span>
            <span className="slash">/</span>
            <strong>{collection ? "Bài đã lưu" : "Khám phá"}</strong>
          </span>
          <span className="corpus-status">
            <i />
            {mode === "demo"
              ? "Dữ liệu minh họa"
              : mode === "elasticsearch"
                ? "Elasticsearch"
                : "Đang kết nối"}
          </span>
        </header>
        <main>
          <section className="hero">
            <div className="hero-copy">
              <div className="eyebrow">
                <span /> MỘT GÓC NHÌN MỚI CHO NGHIÊN CỨU
              </div>
              <h1>
                {collection ? (
                  <>
                    Những ý tưởng
                    <br />
                    <em>bạn muốn giữ lại.</em>
                  </>
                ) : (
                  <>
                    Bắt đầu từ một câu hỏi.
                    <br />
                    <em>Khám phá những ý tưởng lớn.</em>
                  </>
                )}
              </h1>
              <p>
                {collection
                  ? "Bộ sưu tập nghiên cứu của riêng bạn, được lưu trên trình duyệt này."
                  : "Kết nối tri thức. Tìm bài báo phù hợp. Để sự tò mò dẫn lối."}
              </p>
            </div>
            <div className="orbital-art" aria-hidden="true">
              <span className="orbit orbit-one" />
              <span className="orbit orbit-two" />
              <span className="orbit orbit-three" />
              <span className="orbit-core">
                a<span>tlas</span>
                <small>IDEAS IN ORBIT</small>
              </span>
              <i className="orbit-dot dot-one" />
              <i className="orbit-dot dot-two" />
              <i className="orbit-dot dot-three" />
              <span className="art-cross">+</span>
            </div>
          </section>
          <SearchBar query={q} onSearch={search} />
          {(mode === "demo" || items.some((p) => p.id.startsWith("demo-"))) && (
            <div className="demo-note">
              <Icon name="spark" size={15} />
              <span>
                Dữ liệu minh họa · Các bài có ID demo-* là nội dung tổng hợp để
                thử chức năng, không phải bài arXiv thật.
              </span>
            </div>
          )}
          <section
            className={`workspace ${collection ? "collection-workspace" : ""}`}
          >
            {!collection && (
              <aside
                ref={filtersRef}
                id="search-filters"
                className={`filters ${filterOpen ? "filters-open" : ""}`}
                aria-label="Bộ lọc tìm kiếm"
              >
                <div className="filter-title">
                  <h2>
                    <Icon name="sliders" size={17} />
                    Bộ lọc
                  </h2>
                  <button
                    onClick={() =>
                      update({
                        category_code: null,
                        date_from: null,
                        date_to: null,
                        min_words: null,
                        max_words: null,
                        fuzzy: null,
                      })
                    }
                  >
                    Đặt lại
                  </button>
                </div>
                <fieldset>
                  <legend>LĨNH VỰC NGHIÊN CỨU</legend>
                  {categoryError ? (
                    <p className="filter-hint">
                      Chưa tải được lĩnh vực.{" "}
                      <button onClick={() => setRetry((n) => n + 1)}>
                        Thử lại
                      </button>
                    </p>
                  ) : !categories ? (
                    <p className="filter-hint">Đang tải lĩnh vực…</p>
                  ) : (
                    <>
                      <input
                        className="category-search"
                        type="search"
                        placeholder="Tìm mã hoặc tên lĩnh vực"
                        aria-label="Tìm lĩnh vực nghiên cứu"
                        value={categoryQuery}
                        onChange={(event) => setCategoryQuery(event.target.value)}
                      />
                      {visibleCategories.length ? visibleCategories.map((c) => (
                      <label className="checkbox-label" key={c.code}>
                        <input
                          type="checkbox"
                          checked={selected.includes(c.code)}
                          onChange={() =>
                            update({
                              category_code: selected.includes(c.code)
                                ? selected.filter((code) => code !== c.code)
                                : [...selected, c.code],
                            })
                          }
                        />
                        <span title={c.name}>
                          {c.code}
                          <small>{c.name}</small>
                        </span>
                        <b>{c.count}</b>
                      </label>
                      )) : <p className="filter-hint">Không tìm thấy lĩnh vực phù hợp.</p>}
                      {!categoryQuery.trim() && categories.items.length > 10 && (
                        <button
                          className="category-more"
                          type="button"
                          onClick={() => setShowAllCategories((shown) => !shown)}
                        >
                          {showAllCategories ? "Thu gọn" : `Xem tất cả ${categories.items.length} lĩnh vực`}
                        </button>
                      )}
                    </>
                  )}
                </fieldset>
                <fieldset>
                  <legend>NGÀY CÔNG BỐ</legend>
                  <label className="field-label">
                    Từ ngày
                    <input
                      type="date"
                      aria-label="Từ ngày"
                      value={searchParams.get("date_from") || ""}
                      max={searchParams.get("date_to") || undefined}
                      onChange={(e) => update({ date_from: e.target.value })}
                    />
                  </label>
                  <label className="field-label">
                    Đến ngày
                    <input
                      type="date"
                      aria-label="Đến ngày"
                      value={searchParams.get("date_to") || ""}
                      min={searchParams.get("date_from") || undefined}
                      onChange={(e) => update({ date_to: e.target.value })}
                    />
                  </label>
                </fieldset>
                <fieldset>
                  <legend>ĐỘ DÀI TÓM TẮT</legend>
                  <div className="word-inputs">
                    <label className="field-label">
                      Tối thiểu
                      <input
                        type="number"
                        min="0"
                        aria-label="Số từ tối thiểu"
                        placeholder="0"
                        value={searchParams.get("min_words") || ""}
                        onChange={(e) => update({ min_words: e.target.value })}
                      />
                    </label>
                    <span>–</span>
                    <label className="field-label">
                      Tối đa
                      <input
                        type="number"
                        min="0"
                        aria-label="Số từ tối đa"
                        placeholder="Bất kỳ"
                        value={searchParams.get("max_words") || ""}
                        onChange={(e) => update({ max_words: e.target.value })}
                      />
                    </label>
                  </div>
                </fieldset>
                <fieldset>
                  <legend>TÙY CHỌN TÌM KIẾM</legend>
                  <label className="checkbox-label">
                    <input
                      type="checkbox"
                      checked={searchParams.get("fuzzy") === "true"}
                      onChange={(e) =>
                        update({ fuzzy: e.target.checked ? "true" : null })
                      }
                    />
                    <span>
                      Hỗ trợ lỗi gõ<small>Tìm gần đúng từ khóa</small>
                    </span>
                  </label>
                </fieldset>
                <div className="filter-tip">
                  <Icon name="book" size={20} />
                  <p>
                    Mẹo nhỏ
                    <br />
                    <span>
                      Kết hợp chủ đề và khoảng thời gian để tìm sát hơn.
                    </span>
                  </p>
                </div>
              </aside>
            )}
            <div className="results" id="results">
              <div className="results-toolbar">
                <div>
                  <div className="eyebrow">
                    {collection
                      ? "THƯ VIỆN CỦA BẠN"
                      : q
                        ? "KẾT QUẢ KHÁM PHÁ"
                        : "TRONG THƯ VIỆN"}
                  </div>
                  <h2>
                    {collection ? (
                      "Bài báo đã lưu"
                    ) : q ? (
                      <>
                        Kết quả cho <span>“{q}”</span>
                      </>
                    ) : (
                      "Khám phá bài báo"
                    )}
                  </h2>
                  <p role="status" aria-live="polite">
                    {!collection && loading
                      ? "Đang tìm kiếm…"
                      : `${total.toLocaleString("vi-VN")} bài báo${!collection && data ? ` · ${data.took_ms.toLocaleString("vi-VN")} ms` : ""}`}
                  </p>
                </div>
                <div className="result-actions">
                  {!collection && (
                    <>
                      <button
                        className="mobile-filter-button"
                        onClick={() => setFilterOpen(!filterOpen)}
                        aria-expanded={filterOpen}
                        aria-controls="search-filters"
                      >
                        <Icon name="sliders" size={17} />
                        Lọc {activeFilters > 0 && `(${activeFilters})`}
                      </button>
                      <label className="sort-label">
                        <span className="sr-only">Sắp xếp kết quả</span>
                        <select
                          aria-label="Sắp xếp kết quả"
                          value={searchParams.get("sort") || "relevance"}
                          onChange={(e) => update({ sort: e.target.value })}
                        >
                          <option value="relevance">Liên quan nhất</option>
                          <option value="newest">Mới nhất</option>
                          <option value="oldest">Cũ nhất</option>
                        </select>
                      </label>
                    </>
                  )}
                </div>
              </div>
              {!collection && activeFilters > 0 && (
                <div className="active-filters">
                  {[...searchParams.entries()]
                    .filter(([key]) =>
                      [
                        "category_code",
                        "date_from",
                        "date_to",
                        "min_words",
                        "max_words",
                        "fuzzy",
                      ].includes(key),
                    )
                    .map(([key, value], i) => (
                      <button
                        key={`${key}-${i}`}
                        onClick={() =>
                          update({
                            [key]:
                              key === "category_code"
                                ? selected.filter((c) => c !== value)
                                : null,
                          })
                        }
                      >
                        {key === "category_code"
                          ? value
                          : key === "fuzzy"
                            ? "Gần đúng"
                            : `${filterNames[key]}: ${value}`}
                        <Icon name="close" size={12} />
                      </button>
                    ))}
                </div>
              )}
              {!collection && error ? (
                <div className="state-box error-box" role="alert">
                  <Icon name="help" size={30} />
                  <h3>Chưa thể tải kết quả</h3>
                  <p>{error}</p>
                  <button
                    className="primary-button"
                    onClick={() => setRetry((n) => n + 1)}
                  >
                    Thử lại <Icon name="arrow" size={16} />
                  </button>
                </div>
              ) : !collection && loading ? (
                <div aria-label="Đang tải kết quả" aria-busy="true">
                  {[0, 1, 2].map((n) => (
                    <div className="skeleton-card" key={n}>
                      <i />
                      <i />
                      <i />
                      <i />
                    </div>
                  ))}
                </div>
              ) : items.length ? (
                <div className="paper-list">
                  {items.map((paper, index) => (
                    <PaperCard
                      key={paper.id}
                      paper={paper}
                      index={index}
                      saved={saved.some((p) => p.id === paper.id)}
                      onSave={() => toggleSave(paper)}
                    />
                  ))}
                </div>
              ) : (
                <div className="state-box">
                  <span className="empty-icon">
                    <Icon name={collection ? "bookmark" : "search"} size={29} />
                  </span>
                  <h3>
                    {collection
                      ? "Dành một chỗ cho ý tưởng hay"
                      : "Chưa tìm thấy bài báo phù hợp"}
                  </h3>
                  <p>
                    {collection
                      ? "Nhấn biểu tượng lưu trên một bài báo để thêm vào thư viện này."
                      : "Thử từ khóa ngắn hơn hoặc bỏ bớt bộ lọc để khám phá thêm."}
                  </p>
                  <Link href="/" className="text-link">
                    Khám phá thư viện <Icon name="arrow" size={16} />
                  </Link>
                </div>
              )}
              {!collection && !loading && !error && pages > 1 && (
                <nav className="pagination" aria-label="Phân trang">
                  <span>
                    Hiển thị {(page - 1) * 6 + 1}–{Math.min(page * 6, total)} /{" "}
                    {total}
                  </span>
                  <div>
                    <button
                      disabled={page <= 1}
                      aria-label="Trang trước"
                      onClick={() => update({ page: String(page - 1) })}
                    >
                      <Icon
                        name="chevron"
                        size={16}
                        style={{ transform: "rotate(180deg)" }}
                      />
                    </button>
                    {Array.from(
                      { length: Math.min(5, pages) },
                      (_, i) =>
                        Math.min(
                          Math.max(1, page - 2),
                          Math.max(1, pages - 4),
                        ) + i,
                    ).map((n) => (
                      <button
                        key={n}
                        className={n === page ? "current" : ""}
                        aria-current={n === page ? "page" : undefined}
                        onClick={() => update({ page: String(n) })}
                      >
                        {n}
                      </button>
                    ))}
                    <button
                      disabled={page >= pages}
                      aria-label="Trang sau"
                      onClick={() => update({ page: String(page + 1) })}
                    >
                      <Icon name="chevron" size={16} />
                    </button>
                  </div>
                </nav>
              )}
            </div>
          </section>
          <footer className="page-footer">
            <span>
              Paper Atlas <span>·</span> Tri thức mở ra những khả năng mới.
            </span>
            <span>ĐỒ ÁN BIG DATA / HK261</span>
          </footer>
        </main>
      </div>
      {notice && (
        <div className="toast" role="status">
          <Icon name="check" size={18} />
          {notice}
        </div>
      )}
    </div>
  );
}
