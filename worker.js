export default {
  async fetch(request, env) {
    // Sajikan file statis repo (mirror Cloudflare)
    if (env.ASSETS) {
      const res = await env.ASSETS.fetch(request);
      if (res.status !== 404) return res;
    }
    // Fallback: proxy live ke raw GitHub
    const url = new URL(request.url);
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
