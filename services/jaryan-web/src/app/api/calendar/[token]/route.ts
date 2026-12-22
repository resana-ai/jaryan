import { NextResponse } from "next/server";
import { api } from "@/lib/api/client";

/** The private calendar address. Calendar apps cannot sign in, so the address itself is the key; the API knows only its hash. */
export async function GET(_: Request, { params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const missing = () => NextResponse.json({ title: "Calendar not found", status: 404 }, { status: 404 });
  if (!/^[\w-]{43}$/.test(token)) return missing();
  const { data, response } = await (await api()).GET("/v1/calendar-feeds/{token}", { params: { path: { token } }, parseAs: "text" });
  if (response.status === 404) return missing();
  if (!data) return NextResponse.json({ title: "Calendar failed", status: 503 }, { status: 503, headers: { "Retry-After": "300" } });
  return new NextResponse(String(data), {
    headers: { "Content-Type": "text/calendar; charset=utf-8", "Cache-Control": "private, no-store", "X-Robots-Tag": "noindex", "Referrer-Policy": "no-referrer" },
  });
}
