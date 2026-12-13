import os,re,time,math,threading,uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
rooms={}; lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args): pass
 def reply(self,status,body=''):
  b=body.encode(); self.send_response(status); self.send_header('Content-Type','text/plain'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
 def do_GET(self): self.reply(200,'NR relay v12 round sync online') if self.path=='/' else self.reply(404)
 def do_POST(self):
  m=re.fullmatch(r'/v[234567]/([a-f0-9]{16})/([a-f0-9]{32})',self.path)
  if not m:return self.reply(404)
  try:
   n=int(self.headers.get('Content-Length','-1'))
   if not 0<=n<=270336:return self.reply(400)
   raw=self.rfile.read(n).decode('ascii'); raw,_,traffic=raw.partition('\n'); traffic,_,parking=traffic.partition('\n'); parking,_,look=parking.partition('\n'); look,_,control=look.partition('\n'); control,_,name=control.partition('\n'); name=name.strip(); fields=raw.split(',') if raw else []
   if name and not re.fullmatch(r"[A-Za-z0-9_ -]{1,24}",name):return self.reply(400)
   if look and (len(look)>262144 or not re.fullmatch(r'[A-Za-z0-9+/]+={0,2}',look)):return self.reply(400)
   if control:
    cv=list(map(float,control.split(',')))
    if len(cv) not in (7,11) or not all(math.isfinite(x) for x in cv) or not -1<=cv[0]<=1 or any(not 0<=x<=1 for x in cv[1:4]) or any(abs(x)>150 for x in cv[4:7]) or (len(cv)==11 and (any(abs(x)>100000 for x in cv[7:10]) or not 1<=cv[10]<=99 or not cv[10].is_integer())):return self.reply(400)
   rows=[]
   if parking:
    pv=list(map(float,parking.split(',')))
    if len(pv)!=7 or any(not math.isfinite(x) or abs(x)>1000000 for x in pv) or not .8<=sum(x*x for x in pv[3:])<=1.2:return self.reply(400)
   if traffic:
    for row in traffic.split(';'):
     a=row.split(',')
     if len(a)!=8 or not re.fullmatch(r'-?\d{1,12}',a[0]):return self.reply(400)
     v=list(map(float,a[1:]))
     if any(not math.isfinite(x) or abs(x)>1000000 for x in v):return self.reply(400)
     rows.append(row)
    if len(rows)>32:return self.reply(400)
   if raw:
    if len(fields)!=10 or not re.fullmatch(r'-?\d{1,8}',fields[0]) or fields[1] not in ('car','walk') or not re.fullmatch(r'(?:|mark|start|native|nativefinish|nativeabort|nativegate|nativeready|ready1[45]:[a-f0-9]{32}|(?:gate15|green15):[a-f0-9]{32}\.[1-9][0-9]?|green14:[a-f0-9]{32}|nativewait|accept|decline|invite:[a-f0-9]{32})',fields[9]):return self.reply(400)
    vals=list(map(float,fields[2:9]))
    if any(not math.isfinite(x) or abs(x)>1000000 for x in vals) or not .8<=sum(x*x for x in vals[3:])<=1.2:return self.reply(400)
  except (ValueError,UnicodeError):return self.reply(400)
  room,token=m.groups(); now=time.monotonic()
  with lock:
   for key in list(rooms):
    peers=rooms[key]['peers']
    for p in list(peers):
     if now-peers[p][0]>(210 if rooms[key].get("native") and rooms[key].get("go") is not None and rooms[key].get("release") is None else 30):del peers[p]
    if not peers:del rooms[key]
   if room not in rooms and len(rooms)>=100:return self.reply(503)
   r=rooms.setdefault(room,dict(peers={},host=token,finish=None,start=None,winners=[],invite=None,accepted=False,challenger=token,parked={})); peers=r['peers']
   if token not in peers and len(peers)>=8:return self.reply(409)
   if token in peers and now-peers[token][0]<.08:return self.reply(429)
   peers[token]=(now,','.join(fields[:9]) if raw else '')
   names=r.setdefault("names",{})
   for p in list(names):
    if p not in peers:del names[p]
   if name:names[token]=name
   controls=r.setdefault('controls',{})
   for p in list(controls):
    if p not in peers or now-controls[p][0]>.5:del controls[p]
   if control and raw and fields[1]=='car':controls[token]=(now,fields[0],control)
   else:controls.pop(token,None)
   looks=r.setdefault('looks',{})
   for p in list(looks):
    if p not in peers:del looks[p]
   if look:looks[token]=look
   if r['host'] not in peers:r['host']=token
   if r['challenger'] not in peers:r.update(challenger=r['host'],invite=None,accepted=False,start=None,winners=[],finish=None,native=None,timedout=False)
   for p in list(r['parked']):
    if p not in peers:del r['parked'][p]
   if parking and raw and fields[1]=='walk':r['parked'][token]=(fields[0],parking)
   else:r['parked'].pop(token,None)
   if token==r['host']:r['traffic']=(now,fields[0] if raw else '', ';'.join(rows))
   if r.get('native') and r.get('go') is not None and (r['invite'] not in peers or r['challenger'] not in peers):
    r['gate_abort']=True
   elif r['invite'] not in peers or r['challenger'] not in peers: r.update(invite=None,accepted=False,start=None,winners=[],native=None)
   if raw:
    cmd=fields[9]
    if (self.path.startswith(('/v5/','/v6/','/v7/')) or token==r['host']) and (not r.get('native') or r.get('gate_abort') or len(r.get('winners',[]))>=2) and cmd.startswith('invite:') and cmd[7:] in peers and cmd[7:]!=token:
     r.update(modern=set(),leg=1,paired=set(),lights={},green=None,challenger=token,invite=cmd[7:],accepted=False,start=None,winners=[],finish=None,native=None,timedout=False)
    if token==r['invite'] and cmd=='accept' and not r['accepted']:
     r['accepted']=True
     if self.path.startswith('/v7/'):
      r.update(native=uuid.uuid4().hex,winners=[],ready={},modern=set(),leg=1,paired=set(),lights={},green=None,go=None,requested=now,timedout=False,gate={},release=None,gate_abort=False)
    if token==r['invite'] and cmd=='decline' and not r['accepted']:r.update(invite=None,accepted=False,start=None,winners=[],native=None)
   if raw and fields[9]=='native' and token==r['challenger'] and r['accepted'] and r['invite'] in peers and not r.get('native'):
    r['native']=uuid.uuid4().hex; r['winners']=[]; r['ready']={}; r['go']=None; r['requested']=now; r['gate']={}; r['release']=None; r['gate_abort']=False
   if self.path.startswith('/v7/') and r.get('native'):
    pair=(r['challenger'],r['invite'])
    ready=r.setdefault('ready',{})
    if raw and token in pair and r.get('go') is None:
     modern=r.setdefault('modern',set())
     if fields[9] in ('ready14:'+r['native'],'ready15:'+r['native']):
      if fields[9].startswith('ready15:'):modern.add(token)
      else:modern.discard(token)
      ready[token]=now
      r.setdefault('paired',set()).add(token)
     elif fields[9]=='nativeready':
      modern.discard(token)
      ready[token]=now
      r.setdefault('paired',set()).discard(token)
     elif fields[9]=='nativewait':ready.pop(token,None)
    if r.get('go') is None:
     if now-r.get('requested',now)>30:r.update(native=None,accepted=False,invite=None,timedout=True)
     elif all(p in peers and now-ready.get(p,-1e9)<2 and now-peers[p][0]<2 for p in pair):
      states=[peers[p][1].split(',') for p in pair]
      if all(len(v)==9 for v in states) and states[0][0]==states[1][0] and len(r.get('paired',())) in (0,2) and len(r.get('modern',())) in (0,2):r['go']=now
   if r.get('native') and r.get('go') is not None:
    pair=(r['challenger'],r['invite']); gate=r.setdefault('gate',{})
    modern_pair=len(r.get('modern',()))==2
    if raw and token in pair and fields[1]=='car':
     if modern_pair:
      leg=r['leg']
      # The first driver at the next grid invalidates both previous timers.
      if fields[9]==f"gate15:{r['native']}.{leg+1}" and r.get('green') is not None and now>=r['green'] and not r.get('gate_abort'):
       r.update(leg=leg+1,release=None,green=None,go=now,lights={},winners=[])
       gate.clear()
      if fields[9]==f"gate15:{r['native']}.{r['leg']}":gate[token]=now
     elif fields[9]=='nativegate':gate[token]=now
    if raw and token in pair and fields[9]=='nativeabort':r['gate_abort']=True
    if r.get('release') is None and not r.get('gate_abort'):
     if now-r['go']>180:r['gate_abort']=True
     elif all(p in peers and now-gate.get(p,-1e9)<2 for p in pair):
      states=[peers[p][1].split(',') for p in pair]
      if all(len(v)==9 and v[1]=='car' for v in states) and states[0][0]==states[1][0]:r['release']=now+5
    start_at=r.get('release')
    if r.get('paired') and start_at is not None and not r.get('gate_abort'):
     lights=r['lights']
     if raw and token in pair and now>=start_at:
      light_cmd=f"green15:{r['native']}.{r['leg']}" if modern_pair else 'green14:'+r['native']
      if fields[9]==light_cmd and fields[1]=='car':
       lights[token]=now
      elif fields[1]!='car':lights.pop(token,None)
     if r['green'] is None:
      if now-start_at>50:r['gate_abort']=True
      elif all(p in peers and now-lights.get(p,-1e9)<1 for p in pair):
       states=[peers[p][1].split(',') for p in pair]
       if all(len(v)==9 and v[1]=='car' for v in states) and states[0][0]==states[1][0]:
        r['green']=now+0.8
     start_at=r['green']
    if not r.get('gate_abort') and raw and fields[9]=='nativefinish' and start_at is not None and now>=start_at and token in pair and token not in r['winners']:r['winners'].append(token)
   rejection=None
   if raw and fields[9]=='start':
    if token!=r['challenger']:rejection='Only the challenger can start'
    elif not r['invite'] or not r['accepted']:rejection='Wait for opponent acceptance'
    elif fields[1]!='car':rejection='Custom race: enter your car first; native PA launch unavailable'
    elif not r['finish']:rejection='Custom race: mark a finish first'
    elif fields[0]!=r['finish'][0]:rejection='Custom race: return to the finish scene'
    elif math.dist(vals[:3],r['finish'][1])<=25:rejection='Custom race: move more than 25m from finish'
    elif not peers[r['invite']][1].startswith(fields[0]+',car,'):rejection='Custom race: opponent must be driving in same scene'
    elif r['start'] is not None:rejection='Race already started; send a new invitation'
   if raw and fields[1]=='car':
    if token==r['challenger'] and fields[9]=='mark':r.update(finish=(fields[0],vals[:3]),start=None,winners=[])
    if fields[9]=='start' and rejection is None:r.update(start=now+5,winners=[])
    if token in (r['challenger'],r['invite']) and r['start'] is not None and now>=r['start'] and fields[0]==r['finish'][0] and math.dist(vals[:3],r['finish'][1])<12 and token not in r['winners']:r['winners'].append(token)
   msg='No race: host marks finish first'
   if r['finish']:msg='Finish marked: return to start (>25m)'
   if r['invite'] and not r['accepted']:msg='Race invitation pending'
   if r['accepted'] and r['start'] is None:msg='Opponent accepted; host can start'
   if r['start'] is not None:
    msg='Race starts in '+str(math.ceil(r['start']-now)) if now<r['start'] else 'GO! Finishers: '+str(len(r['winners']))
    if token in r['winners']:msg='Finished! Place '+str(r['winners'].index(token)+1)
   if r.get('native'):
    msg='Native race requested; finishers: '+str(len(r['winners']))
    if token in r['winners']:msg='Native finish report: place '+str(r['winners'].index(token)+1)
   if r.get('native') and r.get('go') is None:msg='Native preparation: '+str(sum(now-r.get('ready',{}).get(p,-1e9)<2 for p in (r['challenger'],r['invite'])))+'/2 ready'
   if r.get('native') and r.get('go') is not None:
    if r.get('gate_abort'):msg='Native race cancelled; recovering'
    elif r.get('release') is None:msg='At countdown: '+str(sum(now-r.get('gate',{}).get(p,-1e9)<2 for p in (r['challenger'],r['invite'])))+'/2 ready'
    elif now<r['release']:msg='Shared countdown in '+str(math.ceil(r['release']-now))
    elif r['winners']:msg='Online finish reports: '+str(len(r['winners']))+'/2; '+('You placed '+str(r['winners'].index(token)+1) if token in r['winners'] else 'Keep racing')
   if r.get('timedout'):msg='Native preparation timed out; send a new invitation'
   if rejection:msg=rejection
   result='RACE|'+msg+'\n'+'\n'.join(p+','+v[1] for p,v in peers.items() if p!=token and v[1])
   if self.path.startswith(('/v4/','/v5/','/v6/','/v7/')):
    cancelled=r.get('native') and r.get('gate_abort')
    result+='\nDUEL|'+r['challenger']+'|'+('' if cancelled else r['invite'] or '')+'|'+str(int(r['accepted'] and not cancelled))+'\nROSTER|'+','.join(peers)
   if self.path.startswith(('/v3/','/v4/','/v5/','/v6/','/v7/')):
    stamp,scene,rows=r.get('traffic',(0,'',''))
    result+='\nTRAFFIC|'+scene+'|'+(rows if now-stamp<2 else '')
   if self.path.startswith(('/v5/','/v6/','/v7/')):
    result+='\nHOST|'+r['host']
    for p,(sc,pose) in r['parked'].items():
     if p!=token:result+='\nPARK|'+p+'|'+sc+'|'+pose.replace(',','|')
   if self.path.startswith('/v6/') and r.get('native') and r['accepted'] and token in (r['challenger'],r['invite']):
    result+='\nNATIVE|'+r['native']+'|'+(r['invite'] if token==r['challenger'] else r['challenger'])
   if self.path.startswith('/v7/') and not r.get('gate_abort') and r.get('native') and r['accepted'] and token in (r['challenger'],r['invite']):
    result+='\nCAP15|'+r['native']+'\nCAP14|'+r['native']+'\nNATIVE|'+r['native']+'|'+(r['invite'] if token==r['challenger'] else r['challenger'])+'|'+('go' if r.get('go') is not None else 'prepare')
   if r.get('native') and r.get('go') is not None and token in (r['challenger'],r['invite']):
    state='abort' if r.get('gate_abort') else 'release' if r.get('release') is not None else 'wait'
    key=r['native']
    if state!='abort' and len(r.get('modern',()))==2:key+='.'+str(r['leg'])
    result+='\nSYNC|'+key+'|'+state+'|'+str(max(0,r['release']-now) if state=='release' else 0)
    if r.get('paired') and r.get('green') is not None and not r.get('gate_abort'):
     result+='\nSYNC|'+key+'|green|'+str(max(0,r['green']-now))
   for p,(stamp,sc,ctl) in controls.items():
    if p!=token and raw and sc==fields[0]:result+='\nCTRL|'+p+'|'+sc+'|'+ctl
   for p,name in names.items():
    if p!=token:result+='\nNAME|'+p+'|'+name
   for p,look in looks.items():
    if p!=token:result+='\nLOOK|'+p+'|'+look
  self.reply(200,result)
 def setup(self):
  super().setup(); self.connection.settimeout(5)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
