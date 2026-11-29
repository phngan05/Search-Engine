import { NextRequest } from "next/server";

export async function GET(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const allowed = (path.length === 1 && ["search", "categories", "suggestions", "health"].includes(path[0])) || (path[0] === "papers" && path.length > 1);
  if (!allowed || path.some(p => p === "." || p === "..")) return Response.json({ error: { message: "Endpoint not found" } }, { status: 404 });
  const base = (process.env.API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
  try {
    const upstream = await fetch(`${base}/${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`, {
      cache: "no-store", signal: AbortSignal.timeout(12000), headers: { Accept: "application/json" },
    });
    return Response.json(await upstream.json(), { status: upstream.status });
  } catch {
    return Response.json({ error: { code: "upstream_unavailable", message: "Chưa kết nối được API. Kiểm tra backend và thử lại." } }, { status: 503 });
  }
}
