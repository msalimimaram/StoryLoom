import { NextRequest, NextResponse } from "next/server";

const API_BASE = (process.env.STORYLOOM_API_INTERNAL_URL ?? "http://api:8000/api").replace(/\/$/, "");

export async function POST(request: NextRequest) {
  const origin = request.headers.get("origin");
  const referer = request.headers.get("referer");
  let validOrigin = origin === request.nextUrl.origin;
  if (!origin && referer) {
    try { validOrigin = new URL(referer).origin === request.nextUrl.origin; } catch { validOrigin = false; }
  }
  if (!validOrigin) {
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
