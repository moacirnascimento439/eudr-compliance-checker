// Same-origin proxy: the browser calls /api/..., this handler forwards to the FastAPI service.
// Why: the API address is then read at *runtime* (API_INTERNAL_URL), so one build works on
// localhost, in Docker Compose, in GitHub Codespaces or behind any domain — and no CORS is needed.

const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

// Only forward what the API needs; never pass hop-by-hop or cookie headers along.
const FORWARDED_REQUEST_HEADERS = ["content-type", "accept"];
const FORWARDED_RESPONSE_HEADERS = ["content-type", "content-disposition"];

async function proxy(request: Request, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const { search } = new URL(request.url);
  const target = `${API_INTERNAL_URL}/${path.map(encodeURIComponent).join("/")}${search}`;

  const headers = new Headers();
  for (const name of FORWARDED_REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body: request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer(),
      cache: "no-store",
    });
  } catch {
    return Response.json({ detail: "API unavailable", errors: [] }, { status: 502 });
  }

  const responseHeaders = new Headers();
  for (const name of FORWARDED_RESPONSE_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
}

export { proxy as GET, proxy as POST };
