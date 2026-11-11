import Link from "next/link";
import type { Paper } from "@/lib/types";
import { formatDate, paperUrl } from "@/lib/api";
import Icon from "./Icon";
import Highlight from "./Highlight";

export default function PaperCard({
  paper,
  saved,
  onSave,
  index,
}: {
  paper: Paper;
  saved: boolean;
  onSave: () => void;
  index: number;
}) {
  return (
    <article
      className="paper-card"
      style={{ animationDelay: `${Math.min(index, 5) * 45}ms` }}
    >
      <div className="paper-heading">
        <div className="paper-labels">
          <span className="subject-tag">{paper.category_code[0]}</span>
          <span className="paper-id">{paper.id}</span>
        </div>
        <button
          className={`icon-button save-button ${saved ? "is-saved" : ""}`}
          aria-label={saved ? `Bỏ lưu ${paper.title}` : `Lưu ${paper.title}`}
          aria-pressed={saved}
          title={saved ? "Bỏ lưu bài báo" : "Lưu bài báo"}
          onClick={onSave}
        >
          <Icon name="bookmark" size={19} />
        </button>
      </div>
      <h2>
        <Link href={paperUrl(paper.id)}>
          <Highlight text={paper.highlights?.title?.[0] || paper.title} />
        </Link>
      </h2>
      <p className="authors">{paper.authors}</p>
      <p className="abstract-preview">
        <Highlight text={paper.highlights?.summary?.[0] || paper.summary} />
      </p>
      <div className="paper-footer">
        <span>
          <time dateTime={paper.published_date}>
            {formatDate(paper.published_date)}
          </time>
          <span className="dot">·</span>
          {paper.summary_word_count} từ trong tóm tắt
        </span>
        <Link href={paperUrl(paper.id)}>
          Đọc chi tiết <Icon name="arrow" size={15} />
        </Link>
      </div>
    </article>
  );
}
