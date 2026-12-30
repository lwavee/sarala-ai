export async function POST(request: Request) {
  const origin = process.env.SARALA_DESKTOP_ORIGIN;
  const token = process.env.SARALA_DESKTOP_TOKEN;
  if (
    !origin || !/^http:\/\/127\.0\.0\.1:\d+$/.test(origin) ||
    request.headers.get("origin") !== origin ||
    request.headers.get("host") !== new URL(origin).host ||
    !token || token.length < 32
  ) {
    return Response.json({ detail: "The local desktop bridge is unavailable or unauthorized." }, { status: 403 });
  }

  const body = await request.json().catch(() => null);
  if (body?.app !== "notepad" && body?.app !== "calculator") {
    return Response.json({ detail: "Unsupported application." }, { status: 400 });
  }
  try {
    const backend = await fetch("http://127.0.0.1:18008/api/local-desktop/launch", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ app: body.app }),
      signal: AbortSignal.timeout(5000),
      redirect: "error",
    });
    return Response.json(await backend.json(), { status: backend.status });
  } catch {
    return Response.json({ detail: "Sarala could not confirm the launch. Check Windows before retrying." }, { status: 503 });
  }
}
