"""Controlled mutation experiment: execute only the built-in trusted arithmetic fixture."""
import subprocess, sys, json, tempfile
from pathlib import Path
from .engine import analyze
from .model import FEATURES
BASE='''def subtotal(x, y):
    return x + y

def discount(x):
    return x * 0.9

def tax(x):
    return x * 1.2

def checkout(x, y):
    return tax(discount(subtotal(x, y)))

def invoice(x, y):
    return checkout(x, y)

def refund(x, y):
    return subtotal(x, y)

def preview(x):
    return discount(x)

def status():
    return 'ok'
'''
TESTS='''from shop import checkout, invoice, refund, preview, tax, status

def test_checkout():
    assert abs(checkout(10, 20) - 32.4) < 1e-6

def test_invoice():
    assert abs(invoice(40, 10) - 54) < 1e-6

def test_refund():
    assert refund(3, 4) == 7

def test_preview():
    assert preview(100) == 90

def test_tax():
    assert tax(100) == 120

def test_status():
    assert status() == 'ok'
'''
MUTATIONS=[('x + y','x - y'),('x + y','x + y + 1'),('x + y','x + y + 0'),('x * 0.9','x * 0.8'),('x * 0.9','x * 0.95'),('x * 0.9','x * 9 / 10'),('x * 1.2','x * 1.1'),('x * 1.2','x * 1.3'),('x * 1.2','x * 12 / 10'),('return checkout(x, y)','return checkout(x, y) + 1'),('return subtotal(x, y)','return subtotal(x, y) + 1'),("return 'ok'","return 'down'"),('return discount(x)','return discount(x) + 2'),('return discount(x)','return discount(x) + 0'),('return checkout(x, y)','return checkout(x, y) + 0')]

def demo_result(ranker=None):
    return analyze({'shop.py':BASE.replace('x + y','x - y'),'tests/test_shop.py':TESTS},before={'shop.py':BASE,'tests/test_shop.py':TESTS},ranker=ranker)

def outcomes(code):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); (p/'shop.py').write_text(code); (p/'test_shop.py').write_text(TESTS)
        runner="import test_shop,json; r={}\nfor n in sorted(dir(test_shop)):\n if n.startswith('test_'):\n  try: getattr(test_shop,n)(); r[n]=0\n  except Exception: r[n]=1\nprint(json.dumps(r))"
        return json.loads(subprocess.check_output([sys.executable,'-B','-c',runner],cwd=p,timeout=10))

def dataset():
    assert not any(outcomes(BASE).values()), 'Fixture baseline must pass'
    rows=[]
    for i,(old,new) in enumerate(MUTATIONS):
        code=BASE.replace(old,new,1); result=analyze({'shop.py':code,'tests/test_shop.py':TESTS},before={'shop.py':BASE,'tests/test_shop.py':TESTS}); actual=outcomes(code)
        for test in result['tests']:
            rows.append(dict(zip(FEATURES,test['features']))|{'change_id':f'mutation-{i:02}','failed':actual[test['id'].split('.')[-1]]})
    return rows
