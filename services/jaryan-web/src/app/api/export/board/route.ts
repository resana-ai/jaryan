import { NextResponse } from "next/server";
import { api } from "@/lib/api/client";

/** The board as a CSV file, in the columns that the import reads. */
export async function GET() {
  const { data, response } = await (await api()).GET("/v1/me/tracker.csv", { parseAs: "arrayBuffer" });
  if (!data) return NextResponse.json({ title: response.status === 401 ? "Sign in first" : "Export failed", status: response.status }, { status: response.status });
  return new NextResponse(data as ArrayBuffer, {
    headers: { "Content-Type": "text/csv; charset=utf-8", "Content-Disposition": 'attachment; filename="jaryan-board.csv"', "Cache-Control": "no-store" },
  });
}
