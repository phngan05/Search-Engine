import { Suspense } from "react";
import SearchWorkspace from "@/components/SearchWorkspace";

export default function Home() {
  return <Suspense fallback={<div className="initial-loading">Đang mở thư viện…</div>}><SearchWorkspace /></Suspense>;
}
