"""Sentence retrieval and conservative invoice label classification."""
import json,math,os,subprocess
from pathlib import Path
from functools import lru_cache

native=Path('.localenv/bin/embed')
def model():
    return os.getenv('EMBED_MODEL') or ('apple-en' if native.exists() else '')

@lru_cache(maxsize=1)
def encoder(name):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name)

def vectors(texts):
    if model()=='apple-en':
        data=subprocess.run([str(native)],input=json.dumps(texts),text=True,capture_output=True,check=True,timeout=90)
        return json.loads(data.stdout)
    if not model(): raise RuntimeError('No embedding model configured')
    return encoder(model()).encode(texts,normalize_embeddings=True).tolist()

def norm(v):
    length=math.hypot(*v) or 1
    return [x/length for x in v]

def similarity(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True)) if a and b else 0

prototypes={
    'supplier_name':['seller','vendor','company issuing invoice','goods supplied by'],
    'customer_name':['buyer','customer','purchaser','billed to'],
    'invoice_number':['invoice number','invoice reference','invoice identifier'],
    'invoice_date':['invoice date','date issued'],
    'tax':['sales tax','value added tax'],
    'total':['total due','amount payable','final balance'],
    'subtotal':['subtotal','net before tax'],
    'currency':['currency','currency code'],
    'unknown':['delivery address','payment instructions','other','due date','shipping fee','discount','bank account']
}
def infer(labels):
    examples=[(k,t) for k,vals in prototypes.items() for t in vals]
    vs=list(map(norm,vectors([t for k,t in examples]+labels)))
    for label,v in zip(labels,vs[len(examples):]):
        scores={k:max(similarity(v,w) for (c,_),w in zip(examples,vs) if c==k) for k in prototypes}
        best,second=sorted(scores,key=scores.get,reverse=True)[:2]
        if best!='unknown' and scores[best]>=0.67 and scores[best]-scores[second]>=0.08:
            yield label,best,round(scores[best],3)
