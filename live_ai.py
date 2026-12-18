"""Use synthetic text with no matching rule labels. No extraction fallback allowed."""
import os,subprocess
from pipeline import parse
if not os.getenv('LLM_URL'):
    os.environ['APPLE_LLM']='1'
os.environ.pop('AI_LABELS',None)
text='Issued by Cedar Goods to Pine Works. Invoice reference AB423. Balance payable USD 125.00'
try:
    result=parse(text)
except subprocess.CalledProcessError as exc:
    raise SystemExit('Apple model failed: '+str(exc.stderr)[:500]) from exc
print(result)
if result['invoice_number']!='AB423' or result['total']!='125.00':
    raise SystemExit('FAIL: live model did not recover invoice reference and total')
for field in ('tax','subtotal','invoice_date','line_items'):
    if result[field] is not None: raise SystemExit('FAIL: unsupported '+field)
print('Live extraction passed')
