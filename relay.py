import os,re,time,math,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
rooms={}; lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args): pass
 def reply(self,status,body=''):
  b=body.encode(); self.send_response(status); self.send_header('Content-Type','text/plain'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
 def do_GET(self): self.reply(200,'NR relay v3 online') if self.path=='/' else self.reply(404)
 def do_POST(self):
  m=re.fullmatch(r'/v[23]/([a-f0-9]{16})/([a-f0-9]{32})',self.path)
  if not m:return self.reply(404)
  try:
   n=int(self.headers.get('Content-Length','-1'))
   if not 0<=n<=8192:return self.reply(400)
   raw=self.rfile.read(n).decode('ascii'); raw,_,traffic=raw.partition('\n'); fields=raw.split(',') if raw else []
   rows=[]
   if traffic:
    for row in traffic.split(';'):
     a=row.split(',')
     if len(a)!=8 or not re.fullmatch(r'-?\d{1,12}',a[0]):return self.reply(400)
     v=list(map(float,a[1:]))
     if any(not math.isfinite(x) or abs(x)>1000000 for x in v):return self.reply(400)
     rows.append(row)
    if len(rows)>32:return self.reply(400)
   if raw:
    if len(fields)!=10 or not re.fullmatch(r'-?\d{1,8}',fields[0]) or fields[1] not in ('car','walk') or fields[9] not in ('','mark','start'):return self.reply(400)
    vals=list(map(float,fields[2:9]))
    if any(not math.isfinite(x) or abs(x)>1000000 for x in vals) or not .8<=sum(x*x for x in vals[3:])<=1.2:return self.reply(400)
  except (ValueError,UnicodeError):return self.reply(400)
  room,token=m.groups(); now=time.monotonic()
  with lock:
   for key in list(rooms):
    peers=rooms[key]['peers']
    for p in list(peers):
     if now-peers[p][0]>30:del peers[p]
    if not peers:del rooms[key]
   if room not in rooms and len(rooms)>=100:return self.reply(503)
   r=rooms.setdefault(room,dict(peers={},host=token,finish=None,start=None,winners=[])); peers=r['peers']
   if token not in peers and len(peers)>=8:return self.reply(409)
   if token in peers and now-peers[token][0]<.08:return self.reply(429)
   peers[token]=(now,','.join(fields[:9]) if raw else '')
   if r['host'] not in peers:r['host']=token
   if token==r['host']:r['traffic']=(now,fields[0] if raw else '', ';'.join(rows))
   if raw and fields[1]=='car':
    if token==r['host'] and fields[9]=='mark':r.update(finish=(fields[0],vals[:3]),start=None,winners=[])
    if token==r['host'] and fields[9]=='start' and r['finish'] and fields[0]==r['finish'][0] and math.dist(vals[:3],r['finish'][1])>25:r.update(start=now+5,winners=[])
    if r['start'] is not None and now>=r['start'] and fields[0]==r['finish'][0] and math.dist(vals[:3],r['finish'][1])<12 and token not in r['winners']:r['winners'].append(token)
   msg='No race: host marks finish first'
   if r['finish']:msg='Finish marked: return to start (>25m)'
   if r['start'] is not None:
    msg='Race starts in '+str(math.ceil(r['start']-now)) if now<r['start'] else 'GO! Finishers: '+str(len(r['winners']))
    if token in r['winners']:msg='Finished! Place '+str(r['winners'].index(token)+1)
   result='RACE|'+msg+'\n'+'\n'.join(p+','+v[1] for p,v in peers.items() if p!=token and v[1])
   if self.path.startswith('/v3/'):
    stamp,scene,rows=r.get('traffic',(0,'',''))
    result+='\nTRAFFIC|'+scene+'|'+(rows if now-stamp<2 else '')
  self.reply(200,result)
 def setup(self):
  super().setup(); self.connection.settimeout(5)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
