import Link from "next/link";

export default function Brand() {
  return (
    <Link href="/" className="brand" aria-label="Paper Atlas — Trang chủ">
      <span className="brand-mark">
        <svg viewBox="0 0 32 32" fill="none" aria-hidden="true">
          <path
            d="m7 24 9-18 9 18M11 18h10M6 26h20"
            stroke="currentColor"
            strokeWidth="1.8"
          />
          <circle
            cx="16"
            cy="13"
            r="6"
            stroke="currentColor"
            strokeWidth=".8"
          />
        </svg>
      </span>
      <span>
        paper<span className="brand-light">atlas</span>
        <small>KHÔNG GIAN NGHIÊN CỨU</small>
      </span>
    </Link>
  );
}
