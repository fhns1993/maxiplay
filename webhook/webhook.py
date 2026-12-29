import hashlib
import hmac
import json
import os
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MP_TOKEN = os.environ['MP_ACCESS_TOKEN']
MP_SECRET = os.environ['MP_WEBHOOK_SECRET']
TG_TOKEN = os.environ['TG_TOKEN']
TG_CHAT = os.environ['TG_CHAT_ID']

ROTAS = {
    'subscription_preapproval': '/preapproval/{}',
    'subscription_authorized_payment': '/authorized_payments/{}',
    'payment': '/v1/payments/{}',
}


def assinatura_valida(x_signature, request_id, data_id, segredo):
    partes = dict(p.strip().split('=', 1) for p in x_signature.split(',') if '=' in p)
    ts, v1 = partes.get('ts'), partes.get('v1')
    if not ts or not v1:
        return False
    manifesto = f'id:{data_id.lower()};request-id:{request_id};ts:{ts};'
    esperado = hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, v1)


def mp_get(caminho):
    req = urllib.request.Request('https://api.mercadopago.com' + caminho,
                                 headers={'Authorization': f'Bearer {MP_TOKEN}'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def telegram(texto):
    data = urllib.parse.urlencode({'chat_id': TG_CHAT, 'text': texto}).encode()
    urllib.request.urlopen(f'https://api.telegram.org/bot{TG_TOKEN}/sendMessage', data=data, timeout=15)


def resumo(tipo, d):
    if tipo == 'subscription_preapproval':
        return (f"Assinatura {d.get('status')}\n{d.get('payer_email') or d.get('payer_id')}\n"
                f"{d.get('reason')} R$ {d.get('auto_recurring', {}).get('transaction_amount')}")
    if tipo == 'subscription_authorized_payment':
        return (f"Cobrança da assinatura: {d.get('status')}\npreapproval {d.get('preapproval_id')}\n"
                f"R$ {d.get('transaction_amount')}")
    return (f"Pagamento {d.get('status')}\n{(d.get('payer') or {}).get('email')}\n"
            f"R$ {d.get('transaction_amount')}")


def processar(tipo, data_id):
    try:
        d = mp_get(ROTAS[tipo].format(urllib.parse.quote(data_id)))
        telegram('MaxiPlay\n' + resumo(tipo, d))
    except Exception as e:
        print('erro processando', tipo, data_id, e, flush=True)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'ok')

    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(url.query)
        corpo = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        try:
            evento = json.loads(corpo or b'{}')
        except ValueError:
            evento = {}
        data_id = (q.get('data.id') or [''])[0] or str((evento.get('data') or {}).get('id', ''))
        tipo = (q.get('type') or [''])[0] or evento.get('type', '')
        if url.path != '/webhook' or not assinatura_valida(
                self.headers.get('x-signature', ''), self.headers.get('x-request-id', ''), data_id, MP_SECRET):
            self.send_response(401)
            self.end_headers()
            return
        # Mercado Pago espera 200 rápido; a consulta à API vai em segundo plano.
        self.send_response(200)
        self.end_headers()
        if tipo in ROTAS and data_id:
            threading.Thread(target=processar, args=(tipo, data_id), daemon=True).start()


if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', int(os.environ.get('PORT', 8080))), Handler).serve_forever()
