import { NextResponse } from "next/server";
import { api } from "@/lib/api/client";

/** Interviews and next steps of the signed-in person for any calendar app. */
export async function GET() {
  const { data, response } = await (await api()).GET("/v1/me/calendar.ics", { parseAs: "text" });
  if (response.status === 401) return NextResponse.json({ title: "Sign in first", status: 401 }, { status: 401 });
  if (!data) return NextResponse.json({ title: "Calendar failed", status: response.status }, { status: response.status });
  return new NextResponse(String(data), {
    headers: {
      "Content-Type": "text/calendar; charset=utf-8",
      "Content-Disposition": 'attachment; filename="jaryan.ics"',
      "Cache-Control": "no-store",
    },
  });
}
