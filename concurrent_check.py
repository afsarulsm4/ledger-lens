"""Small synthetic load test with concurrent HTTP clients and the SQLite thread pool."""
import time,statistics,math
from concurrent.futures import ThreadPoolExecutor
from test_system import TestClient,app,base,csv,image,sample

def exercise(job):
    index,body=job
    suffix='png' if index%4==0 else 'csv'
    start=time.monotonic()
    with TestClient(app,headers={'Authorization':'Bearer test-only'}) as client:
        post=client.post(base+'/batches',files={'files':(f'case-{index}.{suffix}',body)})
        doc=post.raise_for_status().json()['documents'][0]
        deadline=start+90
        while time.monotonic()<deadline:
            state=client.get(f'{base}/documents/{doc}/status').raise_for_status().json()
            if state['status']=='completed': break
            if state['status']=='failed': raise RuntimeError(state)
            time.sleep(.1)
        else: raise TimeoutError(doc)
        records=client.get(f'{base}/documents/{doc}/results').raise_for_status().json()
        assert len(records)==1 and records[0]['payload']['total']=='110'
    return time.monotonic()-start

if __name__=='__main__':
    png=image(sample)
    jobs=[(i,png if i%4==0 else csv) for i in range(40)]
    start=time.monotonic()
    with ThreadPoolExecutor(4) as clients:
        elapsed=sorted(clients.map(exercise,jobs))
    duration=time.monotonic()-start
    print('FastAPI TestClient, SQLite, 4 simultaneous clients, 2 worker threads, 30 CSV and 10 PNG uploads')
    print(f'{len(elapsed)}/40 completed with expected total. Elapsed {duration:.3f}s, {len(elapsed)/duration:.2f} files/s, median {statistics.median(elapsed):.3f}s, p95 {elapsed[math.ceil(len(elapsed)*.95)-1]:.3f}s.')
