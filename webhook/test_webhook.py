import hashlib
import hmac
import os

for k in ('MP_ACCESS_TOKEN', 'MP_WEBHOOK_SECRET', 'TG_TOKEN', 'TG_CHAT_ID'):
    os.environ.setdefault(k, 'x')

from webhook import assinatura_valida

segredo = 'segredo'
ts, rid, did = '1704908010', 'req-1', 'ABC123'
v1 = hmac.new(segredo.encode(), f'id:abc123;request-id:{rid};ts:{ts};'.encode(), hashlib.sha256).hexdigest()

assert assinatura_valida(f'ts={ts},v1={v1}', rid, did, segredo)
assert not assinatura_valida(f'ts={ts},v1={v1}', 'outro', did, segredo)
assert not assinatura_valida(f'ts={ts},v1={v1}', rid, did, 'errado')
assert not assinatura_valida('', rid, did, segredo)
print('ok')
