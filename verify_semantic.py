"""Verify paraphrase search against an isolated running stack."""
import os,time
import httpx

def probe(client):
    api='/api/v1'
    headers={'Authorization':'Bearer '+os.environ['APP_TOKEN']}
    ids=[]
    for n,desc in enumerate(('Automobile maintenance','Fresh vegetables','Office stationery')):
        raw=f'invoice_number,supplier_name,description,quantity,unit_price,amount\nR{n},Orbit,{desc},1,50,50\n'.encode()
        res=client.post(api+'/batches',files={'files':(f'{n}.csv',raw)},headers=headers)
        ids.extend(res.raise_for_status().json()['documents'])
    if len(ids)!=3: raise RuntimeError('Sample upload rejected')
    for doc in ids:
        for _ in range(120):
            row=client.get(f'{api}/documents/{doc}/status',headers=headers).raise_for_status().json()
            if row['status']=='completed': break
            if row['status']=='failed': raise RuntimeError(row['error'])
            time.sleep(.5)
        else: raise TimeoutError('Worker did not finish')
    for mode in ('keyword','semantic','hybrid'):
        r=client.get(api+'/search',params={'query':'vehicle repair','mode':mode},headers=headers)
        if r.status_code!=200: raise RuntimeError(f'{mode}: HTTP {r.status_code} {r.text[:180]}')
        hits=r.json()
        print(mode,[(x['name'],round(x['score'],4)) for x in hits],flush=True)
        if mode=='keyword':
            if any(x['id'] in ids for x in hits): raise RuntimeError('Keyword overlap in test data')
        elif not hits or hits[0]['id']!=ids[0]:
            raise RuntimeError('Paraphrase did not rank automobile maintenance first')
    print('Semantic and hybrid verification passed')

if __name__=='__main__':
    with httpx.Client(base_url='http://127.0.0.1:'+os.environ['APP_PORT'],timeout=600) as client:
        probe(client)
