import os, re, time, math, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
rooms={}; lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args): pass # never log invite codes
 def reply(self,status,body=''):
  b=body.encode(); self.send_response(status); self.send_header('Content-Type','text/plain'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
 def do_GET(self): self.reply(200,'NR relay online') if self.path=='/' else self.reply(404)
 def do_POST(self):
  m=re.fullmatch(r'/v1/([a-f0-9]{16})/([a-f0-9]{32})',self.path)
  if not m:return self.reply(404)
  try:
   n=int(self.headers.get('Content-Length','-1'))
   if not 0<=n<=256:return self.reply(400)
   raw=self.rfile.read(n).decode('ascii'); vals=[float(x) for x in raw.split(',')] if raw else []
   if raw and (len(vals)!=7 or any(not math.isfinite(x) or abs(x)>1000000 for x in vals) or not .8<=sum(x*x for x in vals[3:])<=1.2):return self.reply(400)
  except (ValueError,UnicodeError):return self.reply(400)
  room,token=m.groups(); now=time.monotonic()
  with lock:
   for key in list(rooms):
    peers=rooms[key]
    for p in list(peers):
     if now-peers[p][0]>15:del peers[p]
    if not peers:del rooms[key]
   if room not in rooms and len(rooms)>=100:return self.reply(503)
   peers=rooms.setdefault(room,{})
   if token not in peers and len(peers)>=8:return self.reply(409)
   if token in peers and now-peers[token][0]<.08:return self.reply(429)
   peers[token]=(now,raw)
   result='\n'.join(p+','+v[1] for p,v in peers.items() if p!=token and v[1])
  self.reply(200,result)
 def setup(self):
  super().setup(); self.connection.settimeout(5)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
