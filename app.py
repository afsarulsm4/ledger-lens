import os, sqlite3, json, uuid, secrets, hashlib, time, logging
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi import FastAPI, APIRouter, HTTPException, Header, Depends, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pipeline import units, parse, validate, Invoice, number

root=Path(os.getenv('DATA_DIR','data'))
root.mkdir(mode=0o700,exist_ok=True)
pg=os.getenv('DATABASE_URL')
pool=ThreadPoolExecutor(2)
uid=lambda: uuid.uuid4().hex
@contextmanager
def db():
    if pg:
        import psycopg
        from psycopg.rows import dict_row
        conn=psycopg.connect(pg,row_factory=dict_row)
    else:
        conn=sqlite3.connect(root/'db.sqlite',timeout=30)
        conn.row_factory=sqlite3.Row
    try:
        with conn:
            yield lambda sql,*args: conn.execute(sql.replace('?','%s') if pg else sql,args)
    finally: conn.close()

with db() as q:
    if pg: q('select pg_advisory_xact_lock(9483251)')
    for statement in Path('schema.sql').read_text().split(';'):
        if statement.strip(): q(statement)

def authorize(authorization:str=Header(default='')):
    secret=os.getenv('APP_TOKEN')
    if not secret or not secrets.compare_digest(authorization.encode(),('Bearer '+secret).encode()):
        raise HTTPException(401,'Enter the configured access token')

app=FastAPI(title='Ledger Lens')
api=APIRouter(prefix='/api/v1',dependencies=[Depends(authorize)])
def one(cur):
    row=cur.fetchone()
    if not row: raise HTTPException(404,'Unknown record')
    return dict(row)

def process(doc):
    with db() as q:
        if not q("update documents set status='processing' where id=? and status='queued'",doc).rowcount: return
        info=one(q('select * from documents where id=?',doc))
    try:
        records={}
        for n,(location,text,row) in enumerate(units(root/(doc+'.'+info['ext'])),1):
            if not text.strip():
                if info['ext']!='pdf': raise ValueError('Unreadable source')
                with db() as q:
                    q('insert into sources values(?,?,?,?)',doc,n,location,'[No readable text]')
                    q('update documents set done=? where id=?',n,doc)
                continue
            warnings=[]
            data=parse(text,row,warnings=warnings)
            identifier=data['invoice_number']
            group=(str(data['supplier_name']).casefold(),identifier) if identifier else ('unit',n)
            if any(issue.startswith('Check OCR invoice number') for issue in warnings):
                group=('uncertain OCR',n)
            if not identifier and row is None and records and not data['supplier_name'] and data['line_items']:
                group=next(reversed(records))
            if group in records:
                old,refs,issues=records[group]
                refs.append(n)
                issues.extend(warnings)
                for k,v in data.items():
                    if not v: continue
                    if k=='line_items': old[k]=(old[k] or [])+v
                    elif not old[k]: old[k]=v
                    elif old[k]!=v:
                        issues.append('Conflicting '+k)
                        old[k]=None
            else: records[group]=(data,[n],warnings)
            with db() as q:
                q('insert into sources values(?,?,?,?)',doc,n,location,text)
                q('update documents set done=? where id=?',n,doc)
        if not records: raise ValueError('No readable units')
        with db() as q:
            for data,refs,issues in records.values():
                q('insert into invoices values(?,?,?,?,?,?)',uid(),doc,1,json.dumps(data),json.dumps(refs),json.dumps(issues+validate(data)))
            q("update documents set status='completed' where id=?",doc)
            q('insert into history values(?,?,?)',doc,time.time(),'completed')
    except Exception as exc:
        logging.warning('Failed document %s (%s)',doc,type(exc).__name__)
        with db() as q:
            q("update documents set status='failed',error=? where id=?",type(exc).__name__+' — check file format, parser dependencies and model configuration',doc)
            q('insert into history values(?,?,?)',doc,time.time(),'failed '+type(exc).__name__)

if os.getenv('REDIS_URL'):
    from celery import Celery
    celery=Celery('jobs',broker=os.environ['REDIS_URL'])
    task=celery.task(name='process')(process)
def enqueue(doc):
    if not os.getenv('REDIS_URL'):
        pool.submit(process,doc)
        return
    try:
        task.apply_async(args=[doc],retry=False)
    except Exception:
        with db() as q:
            if q("update documents set status='failed',error='Queue unavailable. Retry when the worker is connected.' where id=? and status='queued'",doc).rowcount:
                q('insert into history values(?,?,?)',doc,time.time(),'queue unavailable')

@api.post('/batches',status_code=202)
def upload(files:list[UploadFile]):
    batch=uid()
    accepted=[]
    rejected=[]
    for f in files:
        name=Path(f.filename or 'file').name
        ext=name.split('.')[-1].lower()
        if ext not in 'pdf png jpg jpeg tif tiff xlsx xls csv'.split() or not f.size or f.size>200_000_000:
            rejected.append(name)
            continue
        doc=uid()
        digest=hashlib.sha256()
        with (root/(doc+'.'+ext)).open('xb') as out:
            while chunk:=f.file.read(1024*1024):
                digest.update(chunk)
                out.write(chunk)
        with db() as q:
            q("insert into documents values(?,?,?,?,?,'queued',0,null,?)",doc,batch,name,ext,digest.hexdigest(),time.time())
            q('insert into history values(?,?,?)',doc,time.time(),'queued')
        accepted.append(doc)
        enqueue(doc)
    return dict(id=batch,documents=accepted,rejected=rejected)

@api.get('/batches/{batch}')
def status(batch:str):
    with db() as q: return [dict(r) for r in q('select * from documents where batch=?',batch)]

@api.get('/documents/{doc}/status')
def state(doc:str):
    with db() as q: return one(q('select * from documents where id=?',doc))

@api.post('/documents/{doc}/retry',status_code=202)
def retry(doc:str):
    with db() as q:
        if not q("update documents set status='queued',done=0,error=null where id=? and status='failed'",doc).rowcount:
            raise HTTPException(409,'Only failed jobs can be retried')
        q('delete from sources where doc=?',doc)
        q('insert into history values(?,?,?)',doc,time.time(),'retry')
    enqueue(doc)
    return {'id':doc}

def identity(d):
    return tuple((d[k] or '').strip().casefold() for k in ('supplier_name','invoice_number'))

@api.get('/documents/{doc}/results')
def results(doc:str,offset:int=0,limit:int=50):
    with db() as q:
        others={identity(json.loads(r['payload'])) for r in q('select payload from invoices where doc<>?',doc)}
        rows=[dict(r) for r in q('select * from invoices where doc=? order by id limit ? offset ?',doc,min(max(limit,1),500),max(offset,0))]
        for r in rows:
            for k in ('payload','refs','errors'): r[k]=json.loads(r[k])
            key=identity(r['payload'])
            if all(key) and key in others: r['errors'].append('Possible duplicate or supporting record')
        return rows

@api.get('/documents/{doc}/sources/{n}')
def source(doc:str,n:int):
    with db() as q: return one(q('select * from sources where doc=? and n=?',doc,n))

class Edit(BaseModel):
    confirm_invoice_number:bool=False
    revision:int
    reason:str
    payload:Invoice

@api.patch('/invoices/{invoice}')
def edit(invoice:str,change:Edit):
    if not change.reason.strip(): raise HTTPException(422,'Reason required')
    d=change.payload.model_dump()
    with db() as q:
        old=one(q('select * from invoices where id=?',invoice))
        issues=validate(d)
        if not change.confirm_invoice_number and d['invoice_number']==json.loads(old['payload'])['invoice_number']:
            issues.extend(e for e in json.loads(old['errors']) if e.startswith('Check OCR invoice number'))
        if not q('update invoices set revision=revision+1,payload=?,errors=? where id=? and revision=?',
                 json.dumps(d),json.dumps(issues),invoice,change.revision).rowcount:
            raise HTTPException(409,'Refresh before editing')
        q('delete from embeddings where doc=?',old['doc'])
        q('insert into history values(?,?,?)',old['doc'],time.time(),json.dumps({'before':old,'change':change.model_dump()}))
    return {'revision':change.revision+1}

@api.get('/documents/{doc}/history')
def history(doc:str):
    with db() as q: return [dict(r) for r in q('select * from history where doc=? order by created',doc)]

@api.get('/compare')
def compare(left:str,right:str):
    if left==right: raise HTTPException(422,'Choose different documents')
    groups={}
    with db() as q:
        uncertain=set()
        for r in q('select * from invoices where doc in (?,?)',left,right):
            d=json.loads(r['payload'])
            k=identity(d)
            if any(issue.startswith('Check OCR invoice number') for issue in json.loads(r['errors'])):
                uncertain.add(k)
            pair=groups.setdefault(k if all(k) else (r['id'],),[[],[]])
            pair[int(r['doc']==right)].append(d)
    out=[]
    for k,(a,b) in groups.items():
        diff={}
        if k in uncertain: status='ambiguous'
        elif not a or not b: status='unmatched'
        elif len(a)!=1 or len(b)!=1: status='ambiguous'
        else:
            for field,x in a[0].items():
                y=b[0][field]
                if field in ('subtotal','tax','total') and number(x)!=None and number(x)==number(y): continue
                if x!=y and field not in ('invoice_number','supplier_name'): diff[field]=[x,y]
            status='conflict' if diff else 'matched'
        out.append(dict(key=k,status=status,differences=diff))
    return out

import semantic

def rank(doc,texts,query_vector,descriptions):
    model=semantic.model()
    chunks={hashlib.sha256(t.encode()).hexdigest():t for t in texts if t.strip()}
    with db() as q:
        cached={r['digest']:json.loads(r['vector']) for r in q('select digest,vector from embeddings where doc=? and model=?',doc,model)}
    missing=[k for k in chunks if k not in cached]
    for i in range(0,len(missing),64):
        keys=missing[i:i+64]
        vectors=semantic.vectors([chunks[k] for k in keys])
        with db() as q:
            for k,v in zip(keys,vectors,strict=True):
                cached[k]=semantic.norm(v)
                q('insert into embeddings values(?,?,?,?) on conflict do nothing',doc,model,k,json.dumps(cached[k]))
    return max(((semantic.similarity(query_vector,cached[k])*(1.25 if s in descriptions else 1),s[:160]) for k,s in chunks.items()),default=(0,''))

@api.get('/search')
def search(query:str='',mode:str='keyword',status:str='',offset:int=0):
    if mode not in ('keyword','semantic','hybrid'): raise HTTPException(422,'Unknown search mode')
    with db() as q:
        rows=[dict(r) for r in q('select * from documents order by created desc') if not status or status==r['status']]
    if query.strip():
        try:
            vector=semantic.norm(semantic.vectors([query])[0]) if mode!='keyword' else []
            for r in rows:
                with db() as q:
                    records=[json.loads(i['payload']) for i in q('select payload from invoices where doc=?',r['id'])]
                    descriptions={item['description'] for record in records for item in record.get('line_items') or [] if item.get('description')}
                    fields=list(descriptions)+[str(v) for record in records for k,v in record.items() if v and k!='line_items']
                    fields.extend(i['body'] for i in q('select body from sources where doc=?',r['id']))
                fields.append(r['name'])
                r['score']=0
                if mode!='semantic':
                    for s in fields:
                        i=s.casefold().find(query.casefold())
                        if i>=0:
                            r.update(score=1,snippet=s[max(0,i-40):i+100])
                            break
                if vector and not r['score']:
                    chunks=[line.strip() for s in fields for line in s.splitlines() if len(line.strip())>3]
                    score,snippet=rank(r['id'],chunks,vector,descriptions)
                    r.update(score=score,snippet=snippet)
        except (ImportError,RuntimeError,OSError,semantic.subprocess.SubprocessError) as exc:
            raise HTTPException(503,'Embedding service unavailable. Try keyword search.') from exc
        rows=sorted((r for r in rows if r['score']>0.25),key=lambda r:-r['score'])
    return rows[max(offset,0):max(offset,0)+100]

@app.get('/healthz')
def health():
    with db() as q:
        q('select id from documents limit 1').fetchone()
    return {'status':'ready'}

app.include_router(api)
if Path('frontend/dist').exists(): app.mount('/',StaticFiles(directory='frontend/dist',html=True))
