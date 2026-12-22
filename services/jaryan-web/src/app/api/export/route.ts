import { NextResponse } from "next/server";
import { api } from "@/lib/api/client";

/** Everything Jaryan holds about the signed-in person, as a file. */
export async function GET() {
  const { data, response } = await (await api()).GET("/v1/me/export.json");
  if (!data) return NextResponse.json({ title: "Export failed", status: response.status }, { status: response.status });
  return new NextResponse(JSON.stringify(data, null, 2), {
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Content-Disposition": 'attachment; filename="jaryan-data.json"',
      "Cache-Control": "no-store",
    },
  });
}
