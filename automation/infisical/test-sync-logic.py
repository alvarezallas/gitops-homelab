import runpy,pathlib,base64,json
m=runpy.run_path('/home/alvarense/.cache/infisical-install/cluster-sync.py');decide=m['decide'];validate=m['validate'];cases=[('a','a','a',True,'same'),('a','a','b',True,'apply'),('a','b','a',True,'mirror'),('a','b','b',True,'same'),('a','b','c',True,'conflict'),('a','a','b',False,'mirror'),('a','b','c',False,'mirror')]
for args in cases:assert decide(*args[:4])==args[4]
encode=lambda v:base64.b64encode(v).decode()
validate(encode(b'{"key":"new"}'),encode(b'{"key":"old"}'),'config.json')
for value,old in [(b'',b'old'),(b'\x00',b'old'),(b'{"other":"new"}',b'{"key":"old"}')]:
 try:validate(encode(value),encode(old),'config.json')
 except (ValueError,AssertionError):pass
 else:raise AssertionError('Invalid input accepted')
assert m['decide']('old','new','another',True)=='conflict'
assert not m['protected_edit'](encode(b'old'),encode(b'new'),'old')
assert m['protected_edit'](encode(b'old'),encode(b'old'),'user-edit')
assert not m['protected_edit'](encode(b'old'),encode(b'\x00\xff'),'old')
print('Sync decision table, readonly rotation/binary transition and unsafe-input guards passed; no credentials used')
