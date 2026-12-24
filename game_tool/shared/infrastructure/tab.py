"""Local, user-authorized browser tab capture. Keep only the newest frame."""

import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from game_tool.shared.palette import (
    BUTTER_CREAM,
    CREAM_LIGHT,
    FOREST_GREEN,
    FOREST_INK,
    HOT_PINK,
)

PAGE = (
    f"""<!doctype html><meta charset=utf-8><title>Chess Tool</title>
<style>
body {{background:{BUTTER_CREAM};color:{FOREST_GREEN};font:16px "Segoe UI",sans-serif;max-width:480px;margin:12vh auto;padding:24px}}
button {{padding:14px 22px;border:0;border-radius:9px;background:{HOT_PINK};color:{FOREST_INK};font:600 16px "Segoe UI",sans-serif;cursor:pointer}}
button:disabled {{background:{CREAM_LIGHT};color:{FOREST_GREEN};cursor:default}}
#status {{line-height:1.6}}
</style>"""
    + """
<button id=start>Chia sẻ tab bàn cờ với Chess Tool</button><p id=status></p>
<video muted playsinline hidden></video><canvas hidden></canvas>
<script>
const v=document.querySelector('video'), c=document.querySelector('canvas');
start.onclick=async()=>{
 try {
  start.disabled=true;
  const stream=await navigator.mediaDevices.getDisplayMedia({video:{displaySurface:'browser'},audio:false});
  v.srcObject=stream; await v.play();
  document.querySelector('#status').textContent='Đang gửi bàn cờ. Giữ trang này mở.';
  const track=stream.getVideoTracks()[0];
  while(track.readyState==='live'){
   c.width=v.videoWidth;c.height=v.videoHeight;
   c.getContext('2d').drawImage(v,0,0);
   const blob=await new Promise(resolve=>c.toBlob(resolve,'image/jpeg',0.96));
   const res=await fetch(location.pathname,{method:'POST',body:blob});
   if(!res.ok)throw Error('Chess Tool đã ngừng nhận ảnh.');
   await new Promise(resolve=>setTimeout(resolve,350));
  }
 }catch(e){document.querySelector('#status').textContent=e.message}
 finally{v.srcObject?.getTracks().forEach(t=>t.stop());start.disabled=false}
};
</script>"""
)


class TabCapture:
    def __init__(self):
        route = "/" + secrets.token_urlsafe(24)
        self.latest = None
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path != route:
                    return self.send_error(404)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(PAGE.encode())

            def do_POST(self):
                if self.path != route or self.headers.get("Origin") != owner.origin:
                    return self.send_error(403)
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 8000000:
                    return self.send_error(413)
                owner.latest = time.monotonic(), self.rfile.read(length)
                self.send_response(204)
                self.end_headers()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.url = self.origin + route
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
