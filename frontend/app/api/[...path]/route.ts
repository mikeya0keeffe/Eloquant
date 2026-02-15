import { cookies } from "next/headers";

const backendBaseUrl = process.env.BACKEND_API_BASE_URL || "http://web:8000";

const forwardRequest = async (
  request: Request,
  params: { path: string[] },
): Promise<Response> => {
  const targetPath = params.path.join("/");
  const url = `${backendBaseUrl.replace(/\/$/, "")}/${targetPath}`;

  const headers = new Headers(request.headers);
  headers.delete("host");

  const cookieHeader = cookies().toString();
  if (cookieHeader) {
    headers.set("cookie", cookieHeader);
  }

  const init: RequestInit = {
    method: request.method,
    headers,
    // Follow upstream redirects on the server side so internal hostnames
    // (e.g. web:8000) are never exposed to the browser.
    redirect: "follow",
  };

  if (request.method !== "GET" && request.method !== "HEAD") {
    init.body = await request.text();
  }

  const upstream = await fetch(url, init);

  const responseHeaders = new Headers(upstream.headers);
  const setCookie = upstream.headers.get("set-cookie");
  if (setCookie) {
    responseHeaders.set("set-cookie", setCookie);
  }

  return new Response(upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: responseHeaders,
  });
};

export async function GET(request: Request, { params }: { params: { path: string[] } }) {
  return forwardRequest(request, params);
}

export async function POST(request: Request, { params }: { params: { path: string[] } }) {
  return forwardRequest(request, params);
}

export async function PUT(request: Request, { params }: { params: { path: string[] } }) {
  return forwardRequest(request, params);
}

export async function PATCH(request: Request, { params }: { params: { path: string[] } }) {
  return forwardRequest(request, params);
}

export async function DELETE(request: Request, { params }: { params: { path: string[] } }) {
  return forwardRequest(request, params);
}
