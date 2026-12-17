import { NextRequest, NextResponse } from "next/server";

const API_BASE = (process.env.STORYLOOM_API_INTERNAL_URL ?? "http://api:8000/api").replace(/\/$/, "");

export async function POST(request: NextRequest) {
  if (request.headers.get("origin") && request.headers.get("origin") !== request.nextUrl.origin) {
    return NextResponse.json({ detail: "Cross-origin request rejected." }, { status: 403 });
  }
  const payload = await request.json();
  const upstream = await fetch(`${API_BASE}/auth/register/`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
    cache: "no-store",
  });
  const result = await upstream.json();
  return NextResponse.json(result, { status: upstream.status });
}
