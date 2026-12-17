import { cookies } from "next/headers";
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
  const jar = await cookies();
  const refresh = jar.get("storyloom_refresh")?.value;
  if (refresh) {
    await fetch(`${API_BASE}/auth/token/blacklist/`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ refresh }),
      cache: "no-store",
    }).catch(() => undefined);
  }
  const response = NextResponse.json({ ok: true });
  response.cookies.delete("storyloom_access");
  response.cookies.delete("storyloom_refresh");
  return response;
}
