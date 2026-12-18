"""Reproducible synthetic evaluation. No training or remote provider."""
from test_system import image,api,base,wait,sample,csv
from stress import digital
from fixtures import workbook,legacy,scanned
import time,json,statistics,os,math
from pathlib import Path
import semantic

if semantic.model(): os.environ['AI_LABELS']='1'
runs=[]
def example(i):
    fmt=['CSV','PNG','JPEG','TIFF','PDF','XLSX','XLS','SCAN'][i%8]
    ref=f'INV{300+i}'
    supplier=['Orbit','River','Cedar','Summit','Maple'][i%5]
    amount=100+2*i
    expected=dict(invoice_number=ref,invoice_date='2026-04-05',supplier_name=supplier,customer_name='Lake',subtotal=str(amount),tax='10',total=str(amount+10),currency='USD')
    if fmt in ['PDF','XLSX']:
        return fmt,(digital(2) if fmt=='PDF' else workbook()),[dict(expected,invoice_number=f'INV{n:05d}',supplier_name='Orbit',subtotal='100',total='110') for n in range(2)]
    text=sample.replace('INV123',ref).replace('Orbit',supplier).replace('110',str(amount+10)).replace('100',str(amount)).replace(' 50 |',f' {amount//2} |')
    if (i//8)%3==1:
        text=text.replace('Total:', 'Amount owed:').replace('Currency:', 'Billing currency:')
    elif (i//8)%3==2:
        text=text.replace('Invoice Number:', 'Invoice No:').replace('Supplier:', 'Vendor:').replace('Customer:', 'Buyer:')
    if fmt=='CSV':
        raw=csv.splitlines()[0]+b'\n'+(','.join([*expected.values(),'Cable','2',str(amount//2),str(amount)])+'\n').encode()
    elif fmt=='XLS':
        raw=legacy([csv.decode().splitlines()[0].split(','),[*expected.values(),'Cable',2,amount//2,amount]])
    elif fmt=='SCAN': raw=scanned(image(text))
    else: raw=image(text,fmt)
    return fmt,raw,[expected]

for i in range(64):
    fmt,raw,expected=example(i)
    start=time.perf_counter()
    doc=api.post(base+'/batches',files={'files':('sample.'+('pdf' if fmt=='SCAN' else fmt.lower()),raw)}).json()['documents'][0]
    status=wait(doc)['status']
    rows=api.get(f'{base}/documents/{doc}/results').json()
    elapsed=time.perf_counter()-start
    actual=[r['payload'] for r in sorted(rows,key=lambda r:r['refs'][0])]
    hits=sum(sum(a.get(k)==v for k,v in e.items()) for e,a in zip(expected,actual))
    runs.append(dict(format=fmt,seconds=elapsed,status=status,expected=expected,actual=actual,correct=hits))
Path('evaluation.json').write_text(json.dumps(runs,indent=2))
print('# Synthetic document evaluation\n')
print('64 files across seven formats, with separate scanned and digital PDF groups. 80 expected invoices. Header values scored by source order before corrections. Missing fields count as errors. Timings include upload, polling and results via FastAPI TestClient and SQLite.\n')
print('SCAN uses image-only PDFs. Tests cover header accuracy on generated examples, excluding generalization to new suppliers.\n')
print('Label embedding model',semantic.model() or 'disabled','. Tesseract OCR. No generative model. Repeated PDF and XLSX fixtures, synthetic images with varied labels and amounts. No production or unseen-template accuracy claim.\n')
print('| Format | Header matches | Completed | Failed | Median seconds | p95 seconds |')
print('|---|---|---|---|---|---|')
for fmt in sorted({r['format'] for r in runs})+['Overall']:
    group=[r for r in runs if fmt=='Overall' or r['format']==fmt]
    times=sorted(r['seconds'] for r in group)
    ok=sum(r['status']=='completed' for r in group)
    hits=sum(r['correct'] for r in group)
    n=sum(len(r['expected'])*8 for r in group)
    print(f'| {fmt} | {hits}/{n} ({hits/n:.1%}) | {ok}/{len(group)} ({ok/len(group):.1%}) | {len(group)-ok}/{len(group)} ({1-ok/len(group):.1%}) | {statistics.median(times):.3f} | {times[math.ceil(.95*len(times))-1]:.3f} |')
from item_score import metrics
print()
print(metrics(runs))
