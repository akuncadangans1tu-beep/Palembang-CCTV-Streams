const WATCH_HTML = `<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Palembang CCTV Live</title>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1"></script>
<style>body{background:#0b0f14;color:#eee;font-family:system-ui;margin:0;padding:16px}select,button{background:#161d26;color:#eee;border:1px solid #2a3440;padding:8px;border-radius:6px}video{width:100%;max-width:960px;background:#000;border-radius:8px;margin-top:12px}h1{font-size:20px}#info{color:#8b98a5;font-size:13px;margin-top:8px}</style>
</head><body>
<h1>📹 Palembang CCTV — Live Viewer</h1>
<select id=cam></select> <button id=play>Putar</button>
<video id=v controls playsinline></video>
<div id=info></div>
<script>
var S=[];fetch('/status.json').then(r=>r.json()).then(d=>{S=d.streams;var sel=document.getElementById('cam');S.forEach(function(s,i){var o=document.createElement('option');o.value=i;o.textContent=(s.ok?'🟢 ':'🔴 ')+s.name+' — '+s.group;sel.appendChild(o);});});
var hls=null;function play(){var s=S[document.getElementById('cam').value];if(!s)return;var v=document.getElementById('v');document.getElementById('info').textContent=s.name+' · '+s.group+' · '+(s.resolution||'');if(hls){hls.destroy();hls=null;}
if(Hls.isSupported()){hls=new Hls();hls.loadSource(s.url);hls.attachMedia(v);}else if(v.canPlayType('application/vnd.apple.mpegurl')){v.src=s.url;}v.play().catch(function(){});}
document.getElementById('play').onclick=play;
</script></body></html>`;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/") return Response.redirect(url.origin + "/watch", 302);
    if (url.pathname === "/watch") return new Response(WATCH_HTML, { headers: { "content-type": "text/html; charset=utf-8" } });
    const isPlaylist = /\.(m3u8|m3u)$/i.test(url.pathname);
    let res;
    if (env.ASSETS) { const a = await env.ASSETS.fetch(request); if (a.status !== 404) res = a; }
    if (!res) {
      const target = "https://raw.githubusercontent.com/akuncadangans1tu-beep/Palembang-CCTV-Streams/main" + url.pathname;
      res = await fetch(target, { cf: { cacheTtl: 300, cacheEverything: true } });
    }
    const headers = new Headers(res.headers);
    if (isPlaylist) headers.set("content-type", "text/plain; charset=utf-8");
    headers.set("access-control-allow-origin", "*");
    return new Response(res.body, { status: res.status, headers });
  }
};
