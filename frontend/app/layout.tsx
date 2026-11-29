import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Paper Atlas — Không gian khám phá khoa học",
  description: "Tìm kiếm, khám phá và lưu bài báo khoa học. Một điểm bắt đầu cho những ý tưởng lớn.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="vi"><body>{children}</body></html>;
}
