"""Record a timed asciinema v2 walkthrough of the in-process API."""
import json,time
from test_system import api,base,wait,csv
from stress import digital
from fixtures import workbook
from pathlib import Path
with open('walkthrough.cast','w') as recording:
    print(json.dumps({'version':2,'width':100,'height':30,'timestamp':int(time.time()),'title':'Ledger Lens • API walkthrough'}),file=recording)
    start=time.monotonic()
    def show(title,*lines):
        content='\033[2J\033[H\033[1;36mLedger Lens   /   '+title+'\033[0m\r\n\r\n'+'\r\n'.join(map(str,lines))+'\r\n'
        print(json.dumps([round(time.monotonic()-start,3),'o',content]),file=recording,flush=True)
        print(title,*lines,flush=True)
        time.sleep(3)
    show('01    Upload','POST /api/v1/batches','Two invoices in a PDF, two Excel sheets and a CSV containing a discrepancy.')
    docs=api.post(base+'/batches',files=[('files',('April.pdf',digital(2))),('files',('ledger.xlsx',workbook())),('files',('correction.csv',csv.replace(b'INV123',b'INV00000').replace(b'110',b'120'))),('files',('broken.jpg',b'invalid'))]).json()['documents']
    pdf,excel,correction,bad=docs
    show('02    Processing status',*[f"{r['name']}    {r['status']}    {r['done']} units" for r in map(wait,docs)])
    def compare(a,b):
        return api.get(f'{base}/compare?left={a}&right={b}').json()
    matches=compare(pdf,excel)
    assert len(matches)==2 and all(m['status']=='matched' for m in matches)
    show('03    PDF against Excel',*[f"{m['key']}    {m['status']}" for m in matches])
    url=f'{base}/documents/{correction}'
    row=api.get(url+'/results').json()[0]
    show('04    Inspect evidence',api.get(url+'/sources/1').json()['body'].replace('\n','\r\n'),'',*row['errors'])
    row['payload']['total']='110'
    row['reason']='Verified against PDF and workbook'
    res=api.patch(base+'/invoices/'+row['id'],json=row)
    assert res.status_code==200
    show('05    Correct and revalidate',row['reason'],res.json(),*api.get(url+'/results').json()[0]['errors'])
    found=api.get(base+'/search?query=INV00000').json()
    show('06    Search for INV00000',*[d['name'] for d in found])
    res=api.post(f'{base}/documents/{bad}/retry')
    show('07    Retry corrupted input','Retry HTTP '+str(res.status_code),'Final status '+wait(bad)['status'],'Upload a readable replacement to continue.')
    print(json.dumps([time.monotonic()-start,'o','\r\nEnd of demo\r\n']),file=recording)
