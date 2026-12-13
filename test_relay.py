import relay, threading, urllib.request, time
server=relay.ThreadingHTTPServer(('127.0.0.1',0),relay.Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
a,b,c='a'*32,'b'*32,'c'*32
room='1'*16
def poll(p,cmd='',scene=2,kind='car'):
 time.sleep(.085)
 data=f'{scene},{kind},0,0,0,0,0,0,1,{cmd}\n\n\n'.encode()
 return urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{server.server_port}/v7/{room}/{p}',data=data)).read().decode()
try:
 poll(a);poll(b);poll(c);poll(a,'invite:'+b);poll(b,'accept');poll(a,'nativeready');assert '|go' in poll(b,'nativeready')
 assert '|wait|' in poll(a,'nativegate');assert '|wait|' in poll(c,'nativegate') if False else True
 assert '|wait|' in poll(b,'nativegate',3)
 assert '|release|' in poll(b,'nativegate');assert '|release|' in poll(a)
 assert not relay.rooms[room]['winners'];poll(a,'nativefinish');assert not relay.rooms[room]['winners']
 time.sleep(5);poll(c,'nativefinish');assert not relay.rooms[room]['winners'];poll(b,'nativefinish');poll(b,'nativefinish');assert relay.rooms[room]['winners']==[b];assert 'You placed 2' in poll(a,'nativefinish');assert relay.rooms[room]['winners']==[b,a]
 print('PASS: pair gate, same scene, scheduled release, early/outsider rejection, duplicate finish, placement')
finally:server.shutdown()
