"""Check evidence consistency, local links and browser recording signature."""
from pathlib import Path
import json,re

for name in ('README.md','SUBMISSION.md','ARCHITECTURE.md'):
    for link in re.findall(r'\]\(([^)]+)\)',Path(name).read_text()):
        if '://' not in link: assert Path(link.split('#')[0]).is_file(),link
assert Path('walkthrough.webm').read_bytes()[:4]==bytes.fromhex('1a45dfa3')
assert 'Browser workflow passed' in Path('browser-result.txt').read_text()
assert re.search(r'^OK$',Path('tests.log').read_text(),re.M)
cases=json.loads(Path('evaluation.json').read_text())
assert {r['format'] for r in cases}=={'CSV','JPEG','PNG','TIFF','XLS','XLSX','PDF','SCAN'}
hits=total=0
for case in cases:
    matches=sum(sum(row.get(field)==val for field,val in expected.items()) for expected,row in zip(case['expected'],case['actual']))
    assert matches==case['correct']
    hits+=matches
    total+=sum(len(expected) for expected in case['expected'])
from item_score import metrics
assert metrics(cases) in Path('EVALUATION.md').read_text()
assert f'{hits}/{total}' in Path('EVALUATION.md').read_text()
assert len(json.loads(Path('frontend/package-lock.json').read_text())['packages'])>1
print(f'Local evidence checks passed for {len(cases)} files, {hits}/{total} header matches.')
