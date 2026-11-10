import { Suspense } from "react";
import PaperDetail from "@/components/PaperDetail";

async function PaperContent({ params }: { params: Promise<{ id: string[] }> }) {
  const { id } = await params;
  return <PaperDetail id={id.join("/")} />;
}

export default function PaperPage({ params }: { params: Promise<{ id: string[] }> }) {
  return (
    <Suspense fallback={<div className="initial-loading">Đang mở bài báo…</div>}>
      <PaperContent params={params} />
    </Suspense>
  );
}
