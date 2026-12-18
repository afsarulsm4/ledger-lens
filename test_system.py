import os, tempfile, unittest, io, time
from PIL import Image,ImageDraw,ImageFont
tmp=tempfile.TemporaryDirectory()
os.environ.update(DATA_DIR=tmp.name,APP_TOKEN='test-only')
for k in ('LLM_URL','REDIS_URL','DATABASE_URL','APPLE_LLM','AI_LABELS'): os.environ.pop(k,None)
from fastapi.testclient import TestClient
from app import app,parse,validate
api=TestClient(app,headers={'Authorization':'Bearer test-only'})
base='/api/v1'
sample='''Invoice Number: INV123
Invoice Date: 2026-04-05
Supplier: Orbit
Customer: Lake
Subtotal: 100
Tax: 10
Total: 110
Currency: USD
Item: Cable | 2 | 50 | 100'''
csv=b'invoice_number,invoice_date,supplier_name,customer_name,subtotal,tax,total,currency,description,quantity,unit_price,amount\nINV123,2026-04-05,Orbit,Lake,100,10,110,USD,Cable,2,50,100\n'
def wait(doc):
    for _ in range(2400):
        d=api.get(f'{base}/documents/{doc}/status').json()
        if d['status'] in ('failed','completed'): return d
        time.sleep(.05)
    raise TimeoutError(doc)

def image(text,fmt='PNG'):
    im=Image.new('RGB',(1250,700),'white')
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',42) if os.path.exists('/System/Library/Fonts/Supplemental/Arial.ttf') else ImageFont.load_default(size=42)
    ImageDraw.Draw(im).multiline_text((40,30),text,font=font,fill='black',spacing=18)
    buf=io.BytesIO()
    im.save(buf,fmt)
    return buf.getvalue()

class Tests(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(validate(parse(sample)),[])
        self.assertTrue(validate(parse(sample.replace('110','125'))))
        self.assertIsNone(parse('Supplier: Orbit')['total'])
    def test_auth(self):
        self.assertEqual(TestClient(app).get(base+'/search').status_code,401)
    def test_flow(self):
        response=api.post(base+'/batches',files=[('files',(name,content)) for name,content in
            [('a.csv',csv),('b.csv',csv.replace(b'110',b'150')),('bad.png',b'bad'),('x.exe',b'bad')]]).json()
        a,b,c=response['documents']
        self.assertEqual(response['rejected'],['x.exe'])
        self.assertEqual([wait(x)['status'] for x in (a,b,c)],['completed','completed','failed'])
        self.assertEqual(api.post(f'{base}/documents/{c}/retry').status_code,202)
        self.assertEqual(wait(c)['status'],'failed')
        url=f'{base}/compare?left={a}&right={b}'
        self.assertEqual(api.get(url).json()[0]['status'],'conflict')
        row=api.get(f'{base}/documents/{b}/results').json()[0]
        self.assertTrue(any('duplicate' in e for e in row['errors']))
        row['payload']['total']='110'
        row['reason']='Check against original'
        for code in (200,409):
            self.assertEqual(api.patch(base+'/invoices/'+row['id'],json=row).status_code,code)
        self.assertEqual(api.get(url).json()[0]['status'],'matched')
        self.assertGreaterEqual(len(api.get(base+'/search?query=Orbit').json()),2)
    def test_jpeg(self):
        doc=api.post(base+'/batches',files={'files':('invoice.jpg',image(sample,'JPEG'))}).json()['documents'][0]
        self.assertEqual(wait(doc)['status'],'completed')
    def test_ocr(self):
        doc=api.post(base+'/batches',files={'files':('invoice.png',image(sample))}).json()['documents'][0]
        self.assertEqual(wait(doc)['status'],'completed')
        self.assertEqual(api.get(f'{base}/documents/{doc}/results').json()[0]['payload']['total'],'110')
    def test_pdf(self):
        from pathlib import Path
        pdf=Path('Ai Engineer Task 1.3.pdf')
        from stress import digital
        content=pdf.read_bytes() if pdf.exists() else digital(1)
        doc=api.post(base+'/batches',files={'files':('brief.pdf',content)}).json()['documents'][0]
        self.assertEqual(wait(doc)['status'],'completed')
        self.assertIn('Document Intelligence' if pdf.exists() else 'INV00000',api.get(f'{base}/documents/{doc}/sources/1').json()['body'])
    def test_model_evidence(self):
        from unittest.mock import patch,Mock
        reply=Mock()
        reply.raise_for_status.return_value.json.return_value={'choices':[{'message':{'content':'{"supplier_name":"Orbit","total":"999"}'}}]}
        with patch.dict(os.environ,LLM_URL='http://localhost/mock',LLM_MODEL='mock'),patch('pipeline.httpx.post',return_value=reply):
            fields=parse('Orbit')
            self.assertEqual(fields['supplier_name'],'Orbit')
            self.assertIsNone(fields['total'])
    def test_multiple_sheets(self):
        try: import openpyxl
        except ImportError: self.skipTest('openpyxl unavailable')
        book=openpyxl.Workbook()
        for i,sheet in enumerate([book.active,book.create_sheet()]):
            sheet.append(['Invoice Number','Supplier','Total'])
            sheet.append([str(i),'Orbit',100])
        buf=io.BytesIO()
        book.save(buf)
        doc=api.post(base+'/batches',files={'files':('book.xlsx',buf.getvalue())}).json()['documents'][0]
        self.assertEqual(wait(doc)['done'],2)
    def test_cross_format(self):
        from stress import digital
        raw=csv.replace(b'INV123',b'INV00000')
        ids=api.post(base+'/batches',files=[('files',('test.pdf',digital(1))),('files',('test.csv',raw)),('files',('second.pdf',digital(1)))]).json()['documents']
        for doc in ids: self.assertEqual(wait(doc)['status'],'completed')
        for other in ids[1:]:
            result=api.get(f'{base}/compare?left={ids[0]}&right={other}').json()
            self.assertEqual(result[0]['status'],'matched',result)
    def test_pdf_excel(self):
        from fixtures import workbook
        from stress import digital
        a,b=api.post(base+'/batches',files=[('files',('invoices.pdf',digital(2))),('files',('ledger.xlsx',workbook()))]).json()['documents']
        for doc in (a,b): self.assertEqual(wait(doc)['done'],2)
        results=api.get(base+'/documents/'+b+'/results').json()
        self.assertEqual(len(results),2)
        self.assertEqual(api.get(base+'/documents/'+b+'/sources/2').json()['location'],'May row 2')
        self.assertEqual([r['status'] for r in api.get(f'{base}/compare?left={a}&right={b}').json()],['matched','matched'])
    def test_semantic(self):
        import semantic
        if not semantic.model(): self.skipTest('No embedding model')
        doc=api.post(base+'/batches',files={'files':('maintenance.csv',csv.replace(b'Cable',b'Automobile maintenance'))}).json()['documents'][0]
        self.assertEqual(wait(doc)['status'],'completed')
        for mode in ('semantic','hybrid'):
            rows=api.get(base+'/search',params={'query':'vehicle repair','mode':mode}).json()
            self.assertEqual(rows[0]['id'],doc,[(r['snippet'],r['score']) for r in rows[:3]])
        with __import__('unittest.mock',fromlist=['patch']).patch.dict(os.environ,AI_LABELS='1'):
            fields=parse('Amount owed: 63.50\nBilling currency: USD')
            self.assertEqual(fields['total'],'63.50')
            self.assertEqual(fields['currency'],'USD')
    def test_dashboard(self):
        import re
        html=api.get('/')
        self.assertEqual(html.status_code,200)
        files=re.findall(r'(?:href|src)="(/main-[^"]+)"',html.text)
        self.assertEqual(len(files),2)
        for path in files: self.assertEqual(api.get(path).status_code,200)
    def test_xls(self):
        try: import xlwt,xlrd
        except ImportError: self.skipTest('xlwt and xlrd unavailable')
        book=xlwt.Workbook()
        sheet=book.add_sheet('Bills')
        for i,row in enumerate(csv.decode().splitlines()):
            for j,v in enumerate(row.split(',')): sheet.write(i,j,v)
        buf=io.BytesIO()
        book.save(buf)
        doc=api.post(base+'/batches',files={'files':('legacy.xls',buf.getvalue())}).json()['documents'][0]
        self.assertEqual(wait(doc)['status'],'completed')
        self.assertEqual(api.get(f'{base}/documents/{doc}/results').json()[0]['payload']['total'],'110')
    def test_health(self):
        self.assertEqual(TestClient(app).get('/healthz').json(),{'status':'ready'})
    def test_generative_failure_requires_review(self):
        from unittest.mock import patch
        from subprocess import CalledProcessError
        with patch.dict(os.environ,APPLE_LLM='1'),patch('pipeline.subprocess.run',side_effect=CalledProcessError(1,'extract')):
            warnings=[]
            fields=parse(sample,warnings=warnings)
            self.assertEqual(fields['total'],'110')
            self.assertIn('Generative extraction unavailable',warnings[0])
            with self.assertRaises(CalledProcessError): parse(sample)
    def test_mixed_pdf(self):
        from fixtures import scanned
        from stress import digital
        import pymupdf
        with pymupdf.open(stream=digital(1),filetype='pdf') as pdf:
            with pymupdf.open(stream=scanned(image(sample)),filetype='pdf') as scan:
                pdf.insert_pdf(scan)
            raw=pdf.tobytes()
        doc=api.post(base+'/batches',files={'files':('mixed.pdf',raw)}).json()['documents'][0]
        self.assertEqual(wait(doc)['done'],2)
        results=api.get(f'{base}/documents/{doc}/results').json()
        self.assertEqual({r['payload']['invoice_number'] for r in results},{'INV00000','INV123'})
    def test_probe_with_local_transport(self):
        from deployment_check import verify
        with TestClient(app) as client: verify(client)
    def test_multiple_items_and_decimal_totals(self):
        multi=sample.replace('Cable | 2 | 50 | 100','Cable | 2 | 25.50 | 51.00\nItem: Adapter | 1 | 49 | 49')
        invoice=parse(multi)
        self.assertEqual(len(invoice['line_items']),2)
        self.assertEqual(validate(invoice),[])
        invoice['line_items'][0]['unit_price']='25.45'
        self.assertTrue(any(e.startswith('Row 1') for e in validate(invoice)))
    def test_unsupported_model_outputs(self):
        from unittest.mock import patch,Mock
        reply=Mock()
        reply.raise_for_status.return_value.json.return_value={'choices':[{'message':{'content':'{"line_items":[{},{"description":"Fabricated"}],"customer_name":"Absent"}'}}]}
        with patch.dict(os.environ,LLM_URL='http://localhost/mock',LLM_MODEL='mock'),patch('pipeline.httpx.post',return_value=reply):
            result=parse('Orbit')
            self.assertIsNone(result['customer_name'])
            self.assertIsNone(result['line_items'])
    def test_ocr_ambiguity(self):
        from pipeline import OCRText
        for source,expected in [(OCRText('Invoice Number: INVO0012'),True),('Invoice Number: INVO0012',False)]:
            warnings=[]
            self.assertEqual(parse(source,warnings=warnings)['invoice_number'],'INVO0012')
            self.assertEqual(bool(warnings),expected)
    def test_ocr_review_gate(self):
        from unittest.mock import patch
        from pipeline import OCRText
        with patch('app.units',side_effect=lambda path:iter([('Frame 1',OCRText(sample.replace('INV123','INVO0012')),None)])):
            a,b=api.post(base+'/batches',files=[('files',('a.jpg',b'x')),('files',('b.jpg',b'x'))]).json()['documents']
            for doc in (a,b): self.assertEqual(wait(doc)['status'],'completed')
        url=f'{base}/compare?left={a}&right={b}'
        self.assertEqual(api.get(url).json()[0]['status'],'ambiguous')
        for doc in (a,b):
            row=api.get(f'{base}/documents/{doc}/results').json()[0]
            row['reason']='Verified original invoice number'
            row['confirm_invoice_number']=True
            self.assertEqual(api.patch(base+'/invoices/'+row['id'],json=row).status_code,200)
        self.assertEqual(api.get(url).json()[0]['status'],'matched')
    def test_zero_padded_scan(self):
        from pipeline import ocr
        with Image.open(io.BytesIO(image(sample.replace('INV123','INV00001'),'JPEG'))) as scan:
            result=parse(ocr(scan))
        self.assertEqual(result['invoice_number'],'INV00001')
        self.assertEqual(result['total'],'110')

    def test_ocr_scaling_preserves_small_type(self):
        from unittest.mock import patch
        from pipeline import ocr
        observed=[]
        def read_input(*args,**kwargs):
            with Image.open(io.BytesIO(kwargs['input'])) as frame:
                observed.append(frame.size)
            from subprocess import CompletedProcess
            return CompletedProcess([],0,stdout=b'Example')
        with patch('pipeline.subprocess.run',side_effect=read_input):
            for height in (12,32):
                im=Image.new('L',(1200,500),255)
                for y in range(20,400,80):
                    ImageDraw.Draw(im).rectangle((10,y,200,y+height-1),fill=0)
                ocr(im)
        self.assertEqual(observed,[(1200,500),(1080,450)])
    def test_unsupported_repeated_subtotal(self):
        from unittest.mock import patch
        import subprocess
        raw='{"invoice_number":"AB423","subtotal":"125.00","total":"125.00"}'
        with patch.dict(os.environ,APPLE_LLM='1'),patch('pipeline.subprocess.run',return_value=subprocess.CompletedProcess([],0,stdout=raw)):
            d=parse('Invoice reference AB423. Balance payable USD 125.00')
            self.assertIsNone(d['subtotal'])
            self.assertEqual(d['total'],'125.00')
            self.assertEqual(parse('Subtotal: 125.00\nTotal: 125.00')['subtotal'],'125.00')
