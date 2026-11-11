"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, arxivPaperUrl, formatDate } from "@/lib/api";
import type { Paper } from "@/lib/types";
import Brand from "./Brand";
import Icon from "./Icon";

export default function PaperDetail({ id }: { id: string }) {
  const [paper, setPaper] = useState<Paper | null>(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<Paper>(`papers/${encodeURIComponent(id)}`, controller.signal)
      .then((p) => {
        setPaper(p);
        setError("");
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      });
    return () => controller.abort();
  }, [id, retry]);
  async function copyCitation() {
    if (!paper) return;
    try {
      await navigator.clipboard.writeText(
        `${paper.authors} (${paper.published_date.slice(0, 4)}). ${paper.title}. ${paper.id}.`,
      );
      setCopied(true);
    } catch {
      setCopied(false);
      setError(
        "Không thể sao chép tự động. Bạn có thể chọn và sao chép thông tin bài báo.",
      );
    }
  }
  const arxivUrl = arxivPaperUrl(id);
  return (
    <div className="document-shell">
      <header>
        <Brand />
        <Link href="/" className="text-link">
          <Icon
            name="arrow"
            style={{ transform: "rotate(180deg)" }}
            size={17}
          />
          Về thư viện
        </Link>
      </header>
      <main className="detail-main">
        {error && (
          <div className="error-banner" role="alert">
            {error}
            <button onClick={() => setRetry((n) => n + 1)}>Thử lại</button>
          </div>
        )}
        {!paper && !error && (
          <div className="state-box" aria-busy="true">
            Đang tải bài báo…
          </div>
        )}
        {paper && (
          <>
            <div className="eyebrow">GHI CHÚ NGHIÊN CỨU / {paper.id}</div>
            <div className="detail-tags">
              {paper.category_code.map((c) => (
                <Link
                  href={`/?category_code=${encodeURIComponent(c)}`}
                  className="subject-tag"
                  key={c}
                >
                  {c}
                </Link>
              ))}
            </div>
            <h1>{paper.title}</h1>
            <p className="detail-authors">{paper.authors}</p>
            <div className="detail-metadata">
              <span>
                Công bố<strong>{formatDate(paper.published_date)}</strong>
              </span>
              <span>
                Cập nhật<strong>{formatDate(paper.updated_date)}</strong>
              </span>
              <span>
                Độ dài tóm tắt<strong>{paper.summary_word_count} từ</strong>
              </span>
            </div>
            {id.startsWith("demo-") && (
              <p className="demo-note">
                Bài báo tổng hợp dùng để minh họa chức năng. Không phải bài báo
                arXiv thật.
              </p>
            )}
            <section className="full-abstract">
              <h2>Tóm tắt nghiên cứu</h2>
              <p>{paper.summary}</p>
            </section>
            <div className="detail-actions">
              {arxivUrl && (
                <a
                  className="primary-button"
                  href={arxivUrl}
                  target="_blank"
                  rel="noreferrer"
                >
                  Đọc trên arXiv <Icon name="external" size={17} />
                </a>
              )}
              <button className="secondary-button" onClick={copyCitation}>
                <Icon name={copied ? "check" : "book"} size={17} />
                {copied ? "Đã sao chép" : "Sao chép trích dẫn văn bản"}
              </button>
            </div>
            <p className="detail-footnote">
              Trích dẫn được tạo từ metadata. Kiểm tra lại định dạng theo yêu
              cầu xuất bản.
            </p>
          </>
        )}
      </main>
    </div>
  );
}
