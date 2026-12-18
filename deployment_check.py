"""Probe a running local deployment with synthetic data and no database access."""
import os,time
import httpx

def verify(client):
    client.get('/healthz').raise_for_status()
    assert 'Ledger Lens' in client.get('/').raise_for_status().text
    url='/api/v1'
    assert client.get(url+'/search').status_code==401
    headers={'Authorization':'Bearer '+os.environ['APP_TOKEN']}
    body=b'invoice_number,supplier_name,total,currency\nDEPLOY42,Demo,125,USD\n'
    res=client.post(url+'/batches',headers=headers,files={'files':('probe.csv',body)}).raise_for_status()
    doc=res.json()['documents'][0]
    path=url+'/documents/'+doc
    for _ in range(120):
        status=client.get(path+'/status',headers=headers).raise_for_status().json()
        if status['status']=='completed': break
        if status['status']=='failed': raise RuntimeError(status['error'])
        time.sleep(0.5)
    else: raise TimeoutError('Worker failed to complete the probe')
    record=client.get(path+'/results',headers=headers).raise_for_status().json()[0]
    assert record['payload']['invoice_number']=='DEPLOY42'
    assert record['payload']['total']=='125'
    assert client.get(path+'/sources/1',headers=headers).raise_for_status().json()['location']=='CSV row 2'
    found=client.get(url+'/search',params={'query':'DEPLOY42'},headers=headers).raise_for_status().json()
    assert any(r['id']==doc for r in found)
    print('Application probe passed for',doc)
    from PIL import Image,ImageDraw,ImageFont
    import io
    im=Image.new('RGB',(1200,400),'white')
    ImageDraw.Draw(im).multiline_text((50,40),'Invoice Number: AB423\nSupplier: Cedar\nTotal: 125.00\nCurrency: USD',font=ImageFont.load_default(size=42),fill='black',spacing=20)
    raw=io.BytesIO()
    im.save(raw,'PNG')
    uploaded=client.post(url+'/batches',headers=headers,files={'files':('probe.png',raw.getvalue())}).raise_for_status().json()
    path=url+'/documents/'+uploaded['documents'][0]
    for _ in range(120):
        status=client.get(path+'/status',headers=headers).raise_for_status().json()
        if status['status']=='completed': break
        if status['status']=='failed': raise RuntimeError(status['error'])
        time.sleep(.5)
    else: raise TimeoutError('OCR probe timed out')
    result=client.get(path+'/results',headers=headers).raise_for_status().json()[0]['payload']
    assert result['total']=='125.00',result
    print('OCR worker probe passed')

if __name__=='__main__':
    with httpx.Client(base_url='http://127.0.0.1:'+os.getenv('APP_PORT','8000'),timeout=15) as client:
        verify(client)
