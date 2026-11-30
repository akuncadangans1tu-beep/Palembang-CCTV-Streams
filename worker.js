const BASE = "https://raw.githubusercontent.com/akuncadangans1tu-beep/Palembang-CCTV-Streams/main";
async function asset(env, request, path) {
  if (env.ASSETS) {
    const r = await env.ASSETS.fetch(new Request(new URL(path, request.url)));
    if (r.status !== 404) return r;
  }
  return fetch(BASE + path, { cf: { cacheTtl: 300, cacheEverything: true } });
}
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/") return Response.redirect(url.origin + "/watch", 302);
    if (url.pathname === "/watch" || url.pathname === "/watch.html") {
      const r = await asset(env, request, "/watch.html");
      const h = new Headers(r.headers);
      h.set("content-type", "text/html; charset=utf-8");
      return new Response(r.body, { status: r.status, headers: h });
    }
    const isPlaylist = /\.(m3u8|m3u)$/i.test(url.pathname);
    let res;
    if (env.ASSETS) { const a = await env.ASSETS.fetch(request); if (a.status !== 404) res = a; }
    if (!res) res = await fetch(BASE + url.pathname, { cf: { cacheTtl: 300, cacheEverything: true } });
    const h = new Headers(res.headers);
    if (isPlaylist) h.set("content-type", "text/plain; charset=utf-8");
    h.set("access-control-allow-origin", "*");
    return new Response(res.body, { status: res.status, headers: h });
  }
};
