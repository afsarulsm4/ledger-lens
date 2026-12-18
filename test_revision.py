"""Regression cases from the independent assignment review."""
import os
import unittest
from unittest.mock import patch
import subprocess
import pymupdf
from test_system import api,base,wait,sample,csv
from pipeline import parse,validate


def upload(name,blob):
    res=api.post(base+'/batches',files={'files':(name,blob)})
    doc=res.json()['documents'][0]
    state=wait(doc)
    if state['status']!='completed': raise AssertionError(state)
    return doc,results(doc)

def results(doc):
    return sorted(api.get(f'{base}/documents/{doc}/results').json(),key=lambda r:r['refs'][0])

def pdf(*texts):
    with pymupdf.open() as f:
        for text in texts:
            page=f.new_page()
            page.insert_text((40,50),text,fontname='cour',fontsize=11)
        return f.tobytes()

class ReviewCases(unittest.TestCase):
    def test_conflicting_headers_are_not_last_value_wins(self):
        warnings=[]
        d=parse('Total: 230\nTotal: 110\nTotal: 230\nInvoice Number: AA001\nInvoice Number: BB002',warnings=warnings)
        self.assertIsNone(d['total'])
        self.assertIsNone(d['invoice_number'])
        self.assertIn('Conflicting total: 230 vs 110',warnings)
        self.assertIn('Conflicting invoice_number: AA001 vs BB002',warnings)

    def test_model_cannot_choose_conflicting_amount(self):
        with patch.dict(os.environ,APPLE_LLM='1'),patch('pipeline.subprocess.run',return_value=subprocess.CompletedProcess([],0,stdout='{"total":"110"}')):
            self.assertIsNone(parse('Total: 230\nTotal: 110')['total'])

    def test_equivalent_amounts_and_unknown(self):
        w=[]
        d=parse('Total: 1,200.00\nAmount due: 1200\nTax: unknown\nCustomer: N/A',warnings=w)
        self.assertEqual(d['total'],'1,200.00')
        self.assertIsNone(d['tax'])
        self.assertIsNone(d['customer_name'])
        self.assertIn('Missing tax',validate(d))
        self.assertFalse(any('Conflicting total' in issue for issue in w))

    def test_same_line_and_stacked_labels(self):
        d=parse('Invoice No: X22    Issue Date: 2026-12-02\nBilled to:\nMaple Inc\nSold by: Cedar Ltd | Currency: USD')
        self.assertEqual([d[k] for k in ('invoice_number','invoice_date','customer_name','supplier_name','currency')],
                         ['X22','2026-12-02','Maple Inc','Cedar Ltd','USD'])

    def test_table_layouts(self):
        for line in ('Description   Qty   Price   Amount\nCable         2     50      100',
                     'Qty | Product | Rate | Line Total\n2 | Cable | 50 | 100',
                     'Description Quantity Unit Price Total\nCable 2 50 100',
                     'Service\tAmount\tQty\tRate\nCable\t100\t2\t50'):
            with self.subTest(line=line):
                self.assertEqual(parse(line)['line_items'],parse(sample)['line_items'])

    def test_invoice_table_pdf(self):
        document=sample.replace('Item: Cable | 2 | 50 | 100','Description   Qty   Price   Amount\nUSB Cable     2     35      70\nDesk Pad      1     30      30')
        _,rows=upload('layout.pdf',pdf(document))
        self.assertEqual([i['description'] for i in rows[0]['payload']['line_items']],['USB Cable','Desk Pad'])
        self.assertFalse([e for e in rows[0]['errors'] if 'duplicate' not in e])

    def test_conflicting_columns(self):
        _,rows=upload('columns.csv',b'invoice_number,total,grand total\nA12,110,120\n')
        self.assertIsNone(rows[0]['payload']['total'])
        self.assertIn('Conflicting total: 110 vs 120',rows[0]['errors'])

    def test_conflict_correction_and_history(self):
        doc,rows=upload('ambiguous.pdf',pdf(sample.replace('Total: 110','Total: 230\nTotal: 110')))
        other,_=upload('normal.pdf',pdf(sample))
        url=f'{base}/compare?left={doc}&right={other}'
        self.assertEqual(api.get(url).json()[0]['status'],'ambiguous')
        row=rows[0]
        self.assertIsNone(row['payload']['total'])
        for new_total in (None,'110'):
            row['payload']['total']=new_total
            row['reason']='Checked original'
            self.assertEqual(api.patch(base+'/invoices/'+row['id'],json=row).status_code,200)
            row=results(doc)[0]
            self.assertEqual('Conflicting total: 230 vs 110' in row['errors'],new_total is None)
        self.assertEqual(api.get(url).json()[0]['status'],'matched')
        self.assertIn('230',api.get(f'{base}/documents/{doc}/history').text)

    def test_identical_pdf_pages_preserve_both_records(self):
        doc,rows=upload('duplicate.pdf',pdf(sample,sample))
        self.assertEqual([r['refs'] for r in rows],[[1],[2]])
        for row in rows:
            self.assertEqual(len(row['payload']['line_items']),1)
            self.assertTrue(any('within this document' in e for e in row['errors']))
            self.assertFalse(any('Subtotal expected' in e for e in row['errors']))
        other,_=upload('compare.pdf',pdf(sample))
        self.assertEqual(api.get(f'{base}/compare?left={doc}&right={other}').json()[0]['status'],'ambiguous')
        rows[0]['payload']['invoice_number']='REVIEWED-42'
        rows[0]['reason']='Distinct reference verified'
        self.assertEqual(api.patch(base+'/invoices/'+rows[0]['id'],json=rows[0]).status_code,200)
        self.assertFalse(any('within this document' in e for r in results(doc) for e in r['errors']))

    def test_identical_rows_versus_distinct_items(self):
        _,dupes=upload('two.csv',csv+csv.splitlines(keepends=True)[1])
        self.assertEqual(len(dupes),2)
        self.assertTrue(all(any('within this document' in e for e in d['errors']) for d in dupes))
        ledger=csv.replace(b'Cable,2',b'Cable,1').replace(b'50,100',b'50,50')
        _,invoices=upload('items.csv',ledger+ledger.splitlines(keepends=True)[1].replace(b'Cable',b'Adapter'))
        self.assertEqual(len(invoices),1)
        self.assertEqual(len(invoices[0]['payload']['line_items']),2)
        self.assertEqual(validate(invoices[0]['payload']),[])

    def test_continuation_does_not_revive_conflict(self):
        _,rows=upload('continued.csv',b'invoice_number,supplier_name,total,description\nB20,Lake,120,A\nB20,Lake,130,B\nB20,Lake,120,C\n')
        self.assertIsNone(rows[0]['payload']['total'])
        self.assertEqual(len(rows[0]['payload']['line_items']),3)
        self.assertIn('Conflicting total: 120 vs 130',rows[0]['errors'])

    def test_two_full_invoices_on_one_page(self):
        _,rows=upload('samepage.pdf',pdf(sample+'\n\n'+sample))
        self.assertEqual(len(rows),2)
        for row in rows:
            self.assertEqual(row['refs'],[1])
            self.assertTrue(any('within this document' in e for e in row['errors']))

    def test_unclear_amount_and_item(self):
        for value in ('110 or 120','banana','?','not provided'):
            w=[]
            self.assertIsNone(parse('Total: '+value,warnings=w)['total'])
            self.assertTrue(any(e.startswith('Uncertain total') for e in w))
        _,rows=upload('unclear.csv',csv.replace(b'Cable,2',b'Cable,unknown'))
        self.assertIsNone(rows[0]['payload']['line_items'][0]['quantity'])
        self.assertTrue(any('quantity' in e for e in rows[0]['errors']))

    def test_source_ref_preserved_on_repeated_header(self):
        _,rows=upload('header.pdf',pdf(sample.replace('Invoice Number: INV123','Invoice Number: INV123\nInvoice Number: INV999')))
        self.assertEqual(len(rows),1)
        self.assertIsNone(rows[0]['payload']['invoice_number'])
        self.assertIn('Conflicting invoice_number: INV123 vs INV999',rows[0]['errors'])

    def test_embedding_label_evidence(self):
        import semantic
        if not semantic.model(): self.skipTest('No embedding model')
        text='Invoice identifier: RG923\nGoods supplied by: Harbor'
        self.assertIsNone(parse(text)['invoice_number'])
        with patch.dict(os.environ,AI_LABELS='1'):
            d=parse(text)
            self.assertEqual(d['invoice_number'],'RG923')
            self.assertEqual(d['supplier_name'],'Harbor')
