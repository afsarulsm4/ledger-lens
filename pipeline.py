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

class SheetRow(dict):
    def __init__(self,entries):
        self.entries=list(entries)
        super().__init__(self.entries)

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
                values=SheetRow((k,str(v).strip()) for k,v in zip(header,row) if k and v is not None)
                yield f'{name} row {i}', '\n'.join(f'{k}: {v}' for k,v in values.entries),values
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

MISSING={'not provided','not known','unavailable','unclear','illegible','pending','unreadable','unknown','n/a','na','none','null','not available','not specified','uncertain','?','-','--','tbd'}
MONEY={'total','tax','subtotal'}
HEADERS=tuple(k for k in Invoice.model_fields if k!='line_items')
EXTRA={
    'invoice_number':'invoice code|invoice ref|receipt number|bill no',
    'invoice_date':'issue date|date issued',
    'supplier_name':'sold by|from|merchant',
    'customer_name':'billed to|client|sold to',
    'subtotal':'net amount|net total',
    'tax':'tax amount|sales tax|gst',
    'total':'balance due|invoice total|total due|gross total|amount owed',
    'currency':'billing currency|currency code',
    'description':'product|service|details|item description|product name',
    'quantity':'units','unit_price':'rate|unit cost','amount':'line total|extended price'
}
for _field,_names in EXTRA.items():
    aliases[_field]+='|'+_names
LABELS={label:field for field in HEADERS for label in aliases[field].split('|')}
LABEL_PATTERN='|'.join(re.escape(k).replace(r'\ ',r'\s+') for k in sorted(LABELS,key=len,reverse=True))
LABEL=re.compile(r'(?i)(?:^|[|;]\s*|\s{2,}|(?<=\s)(?=(?:'+LABEL_PATTERN+r')\s*[:=]))('+LABEL_PATTERN+r')\.?(?:\s*[:=#]\s*|\s+-\s+|\s+|$)')
NUMERIC=r'[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?'
ITEM_ROW=re.compile(r'(?i)^item\s*:\s*(.+?)\s*\|\s*('+NUMERIC+r')\s*\|\s*('+NUMERIC+r')\s*\|\s*('+NUMERIC+r')$')

def placeholder(value):
    return not value or value.strip().casefold() in MISSING or '?' in value

def comparable(field,value):
    if field in MONEY and number(value) is not None:
        return number(value)
    return ' '.join(value.casefold().split())

def table_columns(line):
    compact=re.sub(r'(?i)\b(unit price|unit cost|line total|extended price|item description|product name)\b',
                   lambda m:m[0].replace(' ','_'),line)
    cols=[key(x) for x in re.split(r'[|\s;,]+',compact.strip(' |;,'))]
    cols=['amount' if c=='total' else c for c in cols]
    if len(cols)==4 and set(cols)==set(Item.model_fields):
        return cols

def table_item(line,columns):
    # Use column positions from the header. Descriptions may span multiple words.
    cells=[x.strip() for x in re.split(r'\s*[|;\t]\s*',line.strip(' |;'))]
    if len(cells)==1:
        cells=line.split()
        if len(cells)>=4:
            i=columns.index('description')
            cells[i:i+len(cells)-3]=[' '.join(cells[i:i+len(cells)-3])]
    if len(cells)!=4: return None
    fields=dict(zip(columns,cells))
    for k in ('quantity','unit_price','amount'):
        fields[k]=fields[k].lstrip('$€£৳')
        if number(fields[k]) is None: return None
    return Item(**fields)

def parse(s,row=None,*,warnings=None):
    issues=warnings if warnings is not None else []
    data={}
    blocked=set()
    items=[]
    def add(field,value):
        if field not in HEADERS or field in blocked: return
        value=value.strip()
        if placeholder(value):
            blocked.add(field)
            data.pop(field,None)
            issues.append(f'Uncertain {field}: {value or "blank"}')
            return
        if field in MONEY:
            match=re.fullmatch(r'(?:[A-Z]{3}\s+|[$€£৳])?('+NUMERIC+r')(?:\s+[A-Z]{3})?',value)
            if match:
                value=match[1].lstrip('+')
            elif number(value) is None:
                blocked.add(field)
                data.pop(field,None)
                issues.append(f'Uncertain {field}: {value}')
                return
        if field in data and comparable(field,value)!=comparable(field,data[field]):
            issues.append(f'Conflicting {field}: {data[field]} vs {value}')
            data.pop(field)
            blocked.add(field)
        else:
            data.setdefault(field,value)

    unknown=[]
    if row is not None:
        for k,v in getattr(row,'entries',row.items()):
            if k in HEADERS and v: add(k,v)
            elif k not in aliases and v: unknown.append((k,v))
        if row.get('description'): items.append(Item.model_validate(row))
    else:
        columns=pending=None
        for line in s.splitlines():
            line=line.strip()
            if not line: continue
            match=ITEM_ROW.fullmatch(line)
            if match:
                items.append(Item(**dict(zip(Item.model_fields,match.groups()))))
                continue
            layout=table_columns(line)
            if layout:
                columns=layout
                pending=None
                continue
            if columns:
                item=table_item(line,columns)
                if item:
                    items.append(item)
                    continue
            labels=list(LABEL.finditer(line))
            if labels and labels[0].start()==0:
                columns=pending=None
                for i,m in enumerate(labels):
                    k=LABELS[' '.join(m[1].lower().split())]
                    end=labels[i+1].start() if i+1<len(labels) else len(line)
                    v=line[m.end():end].strip(' |;')
                    if v: add(k,v)
                    else: pending=k
                continue
            if pending and ':' not in line:
                add(pending,line)
                pending=None
            elif columns and any(c.isdigit() for c in line):
                issues.append('Check unparsed table row: '+line[:120])
            elif ':' in line:
                k,v=line.split(':',1)
                if k.strip() and v.strip(): unknown.append((k.strip(),v.strip()))
    if os.getenv('AI_LABELS')=='1' and unknown:
        import semantic
        try:
            inferred={label:k for label,k,score in semantic.infer(list(dict.fromkeys(k for k,v in unknown))) if score>=0.72}
            for label,v in unknown:
                if label in inferred: add(inferred[label],v)
        except (ImportError,RuntimeError,OSError,subprocess.SubprocessError):
            issues.append('Label model unavailable. Review extracted fields.')
    for i,item in enumerate(items,1):
        for k in Item.model_fields:
            v=getattr(item,k)
            if placeholder(v) or (k!='description' and number(v) is None):
                setattr(item,k,None)
                issues.append(f'Uncertain item {i} {k}: {v or "blank"}')
    data['line_items']=items or None
    result=Invoice(**data)
    try:
        enrich(result,s,row)
    except (subprocess.SubprocessError, OSError, httpx.HTTPError, ValueError, IndexError, KeyError, TypeError) as exc:
        if warnings is None: raise
        issues.append('Generative extraction unavailable ('+type(exc).__name__+'). Review rule-based values.')
    # A model cannot resolve conflicting evidence by choosing one of the candidates.
    for k in HEADERS:
        value=getattr(result,k)
        if k in blocked or placeholder(value) or (k in MONEY and number(value) is None):
            setattr(result,k,None)
    if (not data.get('subtotal') and result.subtotal and result.subtotal==result.total
            and s.count(result.total)==1 and not re.search(r'(?i)\bsub[ -]?total\b',s)):
        result.subtotal=None
    if isinstance(s,OCRText) and result.invoice_number and re.search(r'(?i)(?:o[0-9]|[0-9]o|oo)',result.invoice_number):
        issues.append('Check OCR invoice number against the original. Letter O and digit 0 may be confused.')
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
                supported=[Item(**item) for item in v if any(item.values()) and all(not placeholder(x) and x in s and (key=='description' or number(x) is not None) for key,x in item.items() if x is not None)]
                if supported and not result.line_items: result.line_items=supported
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
        if not item.get('description'): errors.append(f'Row {i} missing description')
        q,p,a=[read(item,k,f'Row {i} ') for k in ('quantity','unit_price','amount')]
        if None not in (q,p,a): compare(f'Row {i}',q*p,a)
        amounts.append(a)
    if amounts and None not in amounts and sub is not None: compare('Subtotal',sum(amounts),sub)
    return errors

def invoice_blocks(text):
    """Split only repeated invoice starts with separate supplier and total evidence."""
    starts=[m.start() for m in re.finditer(r'(?im)^[ \t]*(?:invoice number|invoice no\.?|invoice #|invoice id|receipt no)\s*[:#= -]',text)]
    if len(starts)<2:
        return [text]
    bounds=[0,*starts[1:],len(text)]
    parts=[text[a:b] for a,b in zip(bounds,bounds[1:])]
    for part in parts:
        labels={LABELS[' '.join(m[1].lower().split())] for line in part.splitlines()
                for m in LABEL.finditer(line.strip())}
        if not {'supplier_name','total'}<=labels:
            return [text]
    return [type(text)(p.strip()) for p in parts]
