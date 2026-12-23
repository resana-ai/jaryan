import { NextResponse } from "next/server";
import { api } from "@/lib/api/client";

const ID = /^[0-9a-f-]{36}$/;

/** A file of the signed-in person's card. Core gives an address that works for one minute; it is not shown anywhere. */
export async function GET(_: Request, { params }: { params: Promise<{ card: string; file: string }> }) {
  const { card, file } = await params;
  if (!ID.test(card) || !ID.test(file)) return NextResponse.json({ title: "File not found", status: 404 }, { status: 404 });
  const { data, response } = await (await api()).GET("/v1/me/tracker/{item_id}/files/{file_id}/link", { params: { path: { item_id: card, file_id: file } } });
  if (!data) return NextResponse.json({ title: "File not available", status: response.status }, { status: response.status });
  return NextResponse.redirect(data.url, { status: 303, headers: { "Cache-Control": "no-store", "Referrer-Policy": "no-referrer" } });
}
