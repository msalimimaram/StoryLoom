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
  const credentials = await request.json();
  const upstream = await fetch(`${API_BASE}/auth/token/`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(credentials),
    cache: "no-store",
  });
  const payload = await upstream.json();
  if (!upstream.ok) return NextResponse.json(payload, { status: upstream.status });

  const response = NextResponse.json({ ok: true });
  const secure = process.env.NODE_ENV === "production";
  response.cookies.set("storyloom_access", payload.access, {
    httpOnly: true, secure, sameSite: "strict", path: "/", maxAge: 10 * 60,
  });
  response.cookies.set("storyloom_refresh", payload.refresh, {
    httpOnly: true, secure, sameSite: "strict", path: "/", maxAge: 7 * 24 * 60 * 60,
  });
  return response;
}
