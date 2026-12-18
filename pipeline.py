import csv, io, json, os, re, subprocess, zipfile
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from pathlib import Path
from PIL import Image, ImageOps
import httpx
from pydantic import BaseModel

class Item(BaseModel):
    description: str | None = None
    quantity: str | None = None
    unit_price: str | None = None
    amount: str | None = None

class Invoice(BaseModel):
    invoice_number: str | None = None
    invoice_date: str | None = None
    supplier_name: str | None = None
    customer_name: str | None = None
    subtotal: str | None = None
    tax: str | None = None
    total: str | None = None
    currency: str | None = None
    line_items: list[Item] | None = None

aliases = dict(invoice_number='invoice number|invoice no|invoice #|receipt no|invoice id',
 invoice_date='invoice date|date',supplier_name='supplier name|supplier|vendor|seller',
 customer_name='customer name|customer|bill to|buyer',subtotal='sub total|subtotal',
 tax='tax|vat',total='grand total|total|amount due',currency='currency',
 description='description|item',quantity='qty|quantity',unit_price='unit price|price',amount='amount')
def key(s):
    s=str(s).strip().lower().replace('_',' ').rstrip('.')
    return next((k for k,v in aliases.items() if s in v.split('|')),s)

class OCRText(str):
    """Source marker retained until extraction so native text stays untouched."""

def ocr(im):
    if im.width*im.height > 40000000:
        raise ValueError('Image too large')
    im=ImageOps.autocontrast(ImageOps.exif_transpose(im).convert('L'))
    if im.width<1000:
        im=im.resize((im.width*2,im.height*2))
    else:
        # Estimate printed line height from the horizontal ink projection.
        # Avoid reducing resolution for small type or dense pages without gaps.
        import statistics
        ink=im.point([255 if i<145 else 0 for i in range(256)])
        rows=ink.getprojection()[1]
        heights=[len(run) for run in bytes(rows).split(b'\x00') if len(run)>=6]
        if len(heights)>=3 and 28<=statistics.median(heights)<=55:
            im=im.resize((round(im.width*.9),round(im.height*.9)),Image.Resampling.BICUBIC)
    buf=io.BytesIO()
    im.save(buf,'PNG')
    return OCRText(subprocess.run(['tesseract','stdin','stdout','--psm','6'],input=buf.getvalue(),
        capture_output=True,timeout=90,check=True).stdout.decode().strip())

def sheets(path,ext):
    if ext=='csv':
        with path.open(encoding='utf-8-sig') as f:
            sample=f.read(4096)
            f.seek(0)
            try: dialect=csv.Sniffer().sniff(sample,delimiters=',;\t')
            except csv.Error: dialect='excel'
            yield 'CSV',csv.reader(f,dialect)
    else:
        import excel
        yield from excel.sheets(path)

def units(path):
    ext=path.suffix[1:].lower()
    if ext in ('csv','xls','xlsx'):
        for name,rows in sheets(path,ext):
            header=None
            for i,row in enumerate(rows,1):
                if not any(x is not None and str(x).strip() for x in row): continue
                if header is None:
                    header=list(map(key,row))
                    continue
                values={k:str(v).strip() for k,v in zip(header,row) if k and v is not None}
                yield f'{name} row {i}', '\n'.join(f'{k}: {v}' for k,v in values.items()),values
    elif ext=='pdf':
        try: import pymupdf
        except ImportError:
            script='''ObjC.import("PDFKit"); function run(a){
            let d=$.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(a[0]));
            if(!d || d.isLocked)throw Error("Invalid PDF");
            let out=[];for(let i=0;i<d.pageCount;i++)out.push(ObjC.unwrap(d.pageAtIndex(i).string)||"");
            return JSON.stringify(out)}'''
            raw=subprocess.check_output(['osascript','-l','JavaScript','-e',script,str(path.resolve())],timeout=120)
            for i,s in enumerate(json.loads(raw),1):
                if not s.strip():
                    import base64
                    render=script.split("let out")[0]+"""let im=d.pageAtIndex(Number(a[1])).thumbnailOfSizeForBox($.NSMakeSize(1650,2200),0);
                    return ObjC.unwrap(im.TIFFRepresentation.base64EncodedStringWithOptions(0))}"""
                    img=subprocess.check_output(['osascript','-l','JavaScript','-e',render,str(path.resolve()),str(i-1)],timeout=60)
                    s=ocr(Image.open(io.BytesIO(base64.b64decode(img))))
                yield f'Page {i}',s,None
            return
        with pymupdf.open(path) as doc:
            if doc.needs_pass: raise ValueError('Encrypted PDF')
            for i,page in enumerate(doc,1):
                s=page.get_text(sort=True)
                if len(s.strip())<15:
                    if page.rect.get_area()*9>40000000: raise ValueError('Oversized page')
                    s=ocr(Image.open(io.BytesIO(page.get_pixmap(dpi=200).tobytes('png'))))
                yield f'Page {i}',s,None
    else:
        with Image.open(path,formats=['JPEG','PNG','TIFF']) as im:
            for i in range(getattr(im,'n_frames',1)):
                im.seek(i)
                yield f'Frame {i+1}',ocr(im),None

def parse(s,row=None,*,warnings=None):
    data={}
    items=[]
    if row is not None:
        data={k:v for k,v in row.items() if k in Invoice.model_fields and k!='line_items' and v}
        if row.get('description'): items.append(Item.model_validate(row))
    else:
        for line in s.splitlines():
            line=line.strip()
            match=re.match(r'(?i)^item\s*:\s*(.+?)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)$',line)
            if match:
                items.append(Item(**dict(zip(Item.model_fields,match.groups()))))
                continue
            for k in list(Invoice.model_fields)[:-1]:
                m=re.match(r'(?i)^(?:'+aliases[k]+r')\.?\s*(?:[:#=-]\s*|\s+)(.+)$',line)
                if m:
                    data[k]=m[1].strip()
                    break
    if os.getenv('AI_LABELS')=='1':
        import semantic
        pairs={k.strip():v.strip() for line in s.splitlines() if ':' in line
               for k,v in [line.split(':',1)] if k.strip() and v.strip() and key(k) not in aliases}
        if pairs:
            for label,field,score in semantic.infer(list(pairs)):
                if score>=0.72 and not data.get(field):
                    data[field]=pairs[label]
    data['line_items']=items or None
    result=Invoice(**data)
    try:
        enrich(result,s,row)
        # One occurrence of the amount cannot prove two separate financial fields.
        if (not data.get('subtotal') and result.subtotal and result.subtotal==result.total
                and s.count(result.total)==1 and not re.search(r'(?i)\bsub[ -]?total\b',s)):
            result.subtotal=None
    except (subprocess.SubprocessError, OSError, httpx.HTTPError, ValueError, IndexError, KeyError, TypeError) as exc:
        if warnings is None: raise
        warnings.append('Generative extraction unavailable ('+type(exc).__name__+'). Review rule-based values.')
    if isinstance(s,OCRText) and warnings is not None and result.invoice_number:
        # Letters and digits may both be valid, so do not silently substitute characters.
        if re.search(r'(?i)(?:[oO][0-9]|[0-9][oO]|[oO]{2,})',result.invoice_number):
            warnings.append('Check OCR invoice number against the original. Letter O and digit 0 may be confused.')
    return result.model_dump()

def enrich(result,s,row):
    if os.getenv('APPLE_LLM')=='1' and row is None and s.strip():
        raw=subprocess.run(['.localenv/bin/extract'],input=s[:6000],text=True,capture_output=True,timeout=90,check=True).stdout
        candidate=Invoice.model_validate_json(raw[raw.index('{'):raw.rindex('}')+1])
        for k,v in candidate.model_dump().items():
            if isinstance(v,str) and v and v in s and not getattr(result,k):
                setattr(result,k,v)
    elif os.getenv('LLM_URL') and row is None and s.strip():
        prompt=Path('prompt.txt').read_text()+json.dumps(Invoice.model_json_schema())
        response=httpx.post(os.environ['LLM_URL'],headers={'Authorization':'Bearer '+os.getenv('LLM_KEY','')},
            json={'model':os.environ['LLM_MODEL'],'temperature':0,'response_format':{'type':'json_object'},
            'messages':[{'role':'system','content':prompt},{'role':'user','content':s[:24000]}]},timeout=60)
        candidate=Invoice.model_validate_json(response.raise_for_status().json()['choices'][0]['message']['content'])
        for k,v in candidate.model_dump().items():
            if k=='line_items' and v:
                supported=[Item(**item) for item in v if any(item.values()) and all(x in s for x in item.values() if x)]
                if supported: result.line_items=supported
            elif isinstance(v,str) and v and v in s and not getattr(result,k):
                setattr(result,k,v)


def number(v):
    if v and re.fullmatch(r'-?(?:\d{1,15}|\d{1,3}(?:,\d{3}){1,4})(?:\.\d{1,6})?',v):
        return Decimal(v.replace(',',''))

def validate(d):
    errors=['Missing '+k for k,v in d.items() if not v]
    try: date.fromisoformat(d['invoice_date'] or '')
    except ValueError: errors.append('Check invoice date')
    if not re.fullmatch('[A-Z]{3}',d['currency'] or ''): errors.append('Check currency')
    tol=Decimal({'JPY':'1','KWD':'0.001'}.get(d['currency'],'0.01'))
    def read(obj,k,prefix=''):
        v=number(obj.get(k))
        if v is None or v<0: errors.append(prefix+'Check '+k)
        return v
    def compare(label,a,b):
        if abs(a.quantize(tol,rounding=ROUND_HALF_UP)-b)>tol:
            errors.append(f'{label} expected {a}, found {b}')
    sub,tax,total=[read(d,k) for k in ('subtotal','tax','total')]
    if None not in (sub,tax,total): compare('Total',sub+tax,total)
    amounts=[]
    for i,item in enumerate(d['line_items'] or [],1):
        q,p,a=[read(item,k,f'Row {i} ') for k in ('quantity','unit_price','amount')]
        if None not in (q,p,a): compare(f'Row {i}',q*p,a)
        amounts.append(a)
    if amounts and None not in amounts and sub is not None: compare('Subtotal',sum(amounts),sub)
    return errors
