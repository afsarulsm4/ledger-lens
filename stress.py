"""Generate a minimal text-only PDF with one unique invoice per page."""
import time
from test_system import api,base,wait,sample

def digital(count):
    data=bytearray(b'%PDF-1.4\n')
    offsets=[]
    def obj(content):
        offsets.append(len(data))
        data.extend(f'{len(offsets)} 0 obj\n{content}\nendobj\n'.encode())
    obj('<< /Type /Catalog /Pages 2 0 R >>')
    refs=' '.join(f'{4+i*2} 0 R' for i in range(count))
    obj(f'<< /Type /Pages /Kids [{refs}] /Count {count} >>')
    obj('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>')
    for i in range(count):
        obj('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents '+str(5+i*2)+' 0 R >>')
        lines=sample.replace('INV123',f'INV{i:05d}').splitlines()
        stream='BT /F1 14 Tf 40 740 Td 22 TL '+''.join(f'({line}) Tj T* ' for line in lines)+'ET'
        obj(f'<< /Length {len(stream)} >>\nstream\n{stream}\nendstream')
    pos=len(data)
    size=len(offsets)+1
    data.extend(f'xref\n0 {size}\n0000000000 65535 f \n'.encode())
    for n in offsets: data.extend(f'{n:010d} 00000 n \n'.encode())
    data.extend(f'trailer\n<< /Root 1 0 R /Size {size} >>\nstartxref\n{pos}\n%%EOF\n'.encode())
    return bytes(data)

if __name__=='__main__':
    from importlib.util import find_spec
    engine='PyMuPDF' if find_spec('pymupdf') else 'PDFKit'
    raw=digital(1000)
    start=time.perf_counter()
    doc=api.post(base+'/batches',files={'files':('large.pdf',raw)}).json()['documents'][0]
    d=wait(doc)
    seconds=time.perf_counter()-start
    assert d['done']==1000 and d['status']=='completed',d
    rows=[]
    for n in (0,500):
        rows.extend(api.get(f'{base}/documents/{doc}/results?offset={n}&limit=500').json())
    assert len(rows)==1000 and {r['payload']['invoice_number'] for r in rows}=={f'INV{i:05d}' for i in range(1000)}
    print(f'Local digital PDF stress test passed. 1,000 pages, 1,000 unique IDs verified. Upload through completion took {seconds:.3f} seconds using {engine} and SQLite. Synthetic text only, no OCR or LLM.')
