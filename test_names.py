import relay, threading, urllib.request, urllib.error,time
s=relay.ThreadingHTTPServer(('127.0.0.1',0),relay.Handler);threading.Thread(target=s.serve_forever,daemon=True).start()
a,b='a'*32,'b'*32
def poll(p,name,room='1'*16):
 time.sleep(.09)
 return urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{s.server_port}/v7/{room}/{p}',data=('2,car,0,0,0,0,0,0,1,\n\n\n\n\n'+name).encode())).read().decode()
try:
 poll(a,'Mat');assert f'NAME|{a}|Mat' in poll(b,'Friend');assert f'NAME|{b}|Friend' in poll(a,'Mat');assert 'NAME|' not in poll(b,'Friend','2'*16)
 try:poll(a,'bad|name');raise AssertionError('invalid accepted')
 except urllib.error.HTTPError as e:assert e.code==400
 print('PASS: names forwarded by session, room isolation, invalid rejection')
finally:s.shutdown()
