import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

type RouteContext = { params: Promise<{ path: string[] }> };

const API_BASE = (process.env.STORYLOOM_API_INTERNAL_URL ?? "http://api:8000/api").replace(/\/$/, "");
const ACCESS_COOKIE = "storyloom_access";
const REFRESH_COOKIE = "storyloom_refresh";

function cookieOptions(maxAge: number) {
  return {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "strict" as const,
    path: "/",
    maxAge,
  };
}

function sameOrigin(request: NextRequest) {
  const origin = request.headers.get("origin");
  if (origin) return origin === request.nextUrl.origin;
  const referer = request.headers.get("referer");
  if (!referer) return false;
  try {
    return new URL(referer).origin === request.nextUrl.origin;
  } catch {
    return false;
  }
}

async function proxy(request: NextRequest, context: RouteContext) {
  if (!["GET", "HEAD", "OPTIONS"].includes(request.method) && !sameOrigin(request)) {
    return NextResponse.json({ detail: "Cross-origin request rejected." }, { status: 403 });
  }

  const { path } = await context.params;
  const endpoint = path.join("/");
  const target = `${API_BASE}/${endpoint}/${request.nextUrl.search}`;
  const jar = await cookies();
  let access = jar.get(ACCESS_COOKIE)?.value;
  const refresh = jar.get(REFRESH_COOKIE)?.value;

  const send = async (token?: string) => {
    const headers = new Headers();
    const contentType = request.headers.get("content-type");
    if (contentType) headers.set("content-type", contentType);
    headers.set("accept", request.headers.get("accept") ?? "application/json");
    const range = request.headers.get("range");
    if (range) headers.set("range", range);
    const ifRange = request.headers.get("if-range");
    if (ifRange) headers.set("if-range", ifRange);
    if (token) headers.set("authorization", `Bearer ${token}`);
    const body = ["GET", "HEAD"].includes(request.method) ? undefined : await request.clone().arrayBuffer();
    return fetch(target, { method: request.method, headers, body, cache: "no-store" });
  };

  let upstream = await send(access);
  let rotatedRefresh: string | undefined;
  if (upstream.status === 401 && refresh) {
    const refreshed = await fetch(`${API_BASE}/auth/token/refresh/`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ refresh }),
      cache: "no-store",
    });
    if (refreshed.ok) {
      const tokens = await refreshed.json();
      access = tokens.access;
      rotatedRefresh = tokens.refresh;
      upstream = await send(access);
    } else {
      access = undefined;
      jar.delete(ACCESS_COOKIE);
      jar.delete(REFRESH_COOKIE);
    }
  }

  const responseHeaders = new Headers();
  const upstreamType = upstream.headers.get("content-type");
  if (upstreamType) responseHeaders.set("content-type", upstreamType);
  const disposition = upstream.headers.get("content-disposition");
  if (disposition) responseHeaders.set("content-disposition", disposition);
  for (const header of ["content-range", "accept-ranges", "content-length"]) {
    const value = upstream.headers.get(header);
    if (value) responseHeaders.set(header, value);
  }
  responseHeaders.set("cache-control", "private, no-store");
  const response = new NextResponse(upstream.status === 204 ? null : await upstream.arrayBuffer(), {
    status: upstream.status,
    headers: responseHeaders,
  });

  if (access && access !== jar.get(ACCESS_COOKIE)?.value) {
    response.cookies.set(ACCESS_COOKIE, access, cookieOptions(10 * 60));
  }
  if (rotatedRefresh) {
    response.cookies.set(REFRESH_COOKIE, rotatedRefresh, cookieOptions(7 * 24 * 60 * 60));
  }
  return response;
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
