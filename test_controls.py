import relay, threading, urllib.request, urllib.error,time
s=relay.ThreadingHTTPServer(('127.0.0.1',0),relay.Handler);threading.Thread(target=s.serve_forever,daemon=True).start()
a,b='a'*32,'b'*32
def poll(p,ctl='',scene=2,kind='car'):
 time.sleep(.09)
 data=f'{scene},{kind},0,0,0,0,0,0,1,\n\n\n\n{ctl}'.encode()
 return urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{s.server_port}/v7/{"1"*16}/{p}',data=data)).read().decode()
try:
 ctl='-0.5,0.8,0.1,0,10,0,20';poll(a,ctl);assert f'CTRL|{a}|2|{ctl}' in poll(b);assert 'CTRL|' not in poll(b,scene=3)
 time.sleep(.6);assert 'CTRL|' not in poll(b);poll(a,ctl);poll(a,kind='walk');assert 'CTRL|' not in poll(b)
 for invalid in ['nan,0,0,0,0,0,0','2,0,0,0,0,0,0','0,0,0,0,999,0,0']:
  try:poll(a,invalid);raise AssertionError('invalid accepted')
  except urllib.error.HTTPError as e:assert e.code==400
 print('PASS: controls forwarding, scene isolation, expiry, walking clear, invalid rejection')
finally:s.shutdown()
