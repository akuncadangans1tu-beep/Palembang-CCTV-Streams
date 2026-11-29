export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // Root -> redirect ke playlist biar tidak 404
    if (url.pathname === "/") {
      return Response.redirect(url.origin + "/streams.m3u8", 302);
    }
    // Sajikan static assets repo
    if (env.ASSETS) {
      const res = await env.ASSETS.fetch(request);
      if (res.status !== 404) return res;
    }
    // Fallback proxy live ke raw GitHub
    const target = "https://raw.githubusercontent.com/akuncadangans1tu-beep/Palembang-CCTV-Streams/main" + url.pathname;
    const res = await fetch(target, { cf: { cacheTtl: 300, cacheEverything: true } });
    return new Response(res.body, {
      status: res.status,
      headers: {
        "content-type": res.headers.get("content-type") || "application/octet-stream",
        "access-control-allow-origin": "*",
        "cache-control": "public, max-age=300"
      }
    });
  }
};
