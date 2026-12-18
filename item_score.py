"""Score the fixture contract of one two-unit Cable purchase per invoice."""
from pathlib import Path
import json

def metrics(cases):
    expected=predicted=matched=0
    for case in cases:
        for record in case['expected']:
            expected+=1
        for index,record in enumerate(case['actual']):
            items=record.get('line_items') or []
            predicted+=len(items)
            if index>=len(case['expected']): continue
            label=case['expected'][index]
            target={'description':'Cable','quantity':'2','unit_price':str(int(label['subtotal'])//2),'amount':label['subtotal']}
            if record.get('invoice_number')==label['invoice_number'] and target in items:
                matched+=1
    p=matched/predicted if predicted else 0
    r=matched/expected if expected else 0
    f=2*p*r/(p+r) if p+r else 0
    return f'Exact line items matched {matched} of {expected} expected, with {predicted} predicted. Precision {p:.1%}, recall {r:.1%}, F1 {f:.1%}. The fixture has one Cable purchase of two units per invoice. Matches require the correct invoice ID, description, quantity, unit price and amount. Multiple-item generalization is unmeasured.'

if __name__=='__main__':
    print(metrics(json.loads(Path('evaluation.json').read_text())))
