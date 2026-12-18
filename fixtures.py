from io import BytesIO
from zipfile import ZipFile
from xml.sax.saxutils import escape

def workbook():
    """Two-sheet OOXML example with row headers and one invoice per sheet."""
    out=BytesIO()
    rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    main='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    def links(kind,targets):
        return '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(
            f'<Relationship Id="rId{i}" Type="{rel}/{kind}" Target="{t}"/>' for i,t in enumerate(targets,1))+'</Relationships>'
    with ZipFile(out,'w') as z:
        paths=['worksheets/sheet1.xml','worksheets/sheet2.xml']
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'+''.join(f'<Override PartName="/xl/{p}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for p in paths)+'</Types>')
        z.writestr('_rels/.rels',links('officeDocument',['xl/workbook.xml']))
        z.writestr('xl/_rels/workbook.xml.rels',links('worksheet',paths))
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets><sheet name="April" sheetId="1" r:id="rId1"/><sheet name="May" sheetId="2" r:id="rId2"/></sheets></workbook>')
        for i,p in enumerate(paths):
            rows=['invoice_number invoice_date supplier_name customer_name subtotal tax total currency description quantity unit_price amount'.split(),
                [f'INV{i:05d}','2026-04-05','Orbit','Lake',100,10,110,'USD','Cable',2,50,100]]
            body=''
            for n,row in enumerate(rows,1):
                body+=f'<row r="{n}">'
                for j,v in enumerate(row):
                    cell=f'{chr(65+j)}{n}'
                    body+=f'<c r="{cell}"><v>{v}</v></c>' if isinstance(v,int) else f'<c r="{cell}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'
                body+='</row>'
            z.writestr('xl/'+p,f'<worksheet xmlns="{main}"><sheetData>{body}</sheetData></worksheet>')
    return out.getvalue()

def legacy(rows):
    import xlwt
    out=BytesIO()
    book=xlwt.Workbook()
    sheet=book.add_sheet('Invoices')
    for i,row in enumerate(rows):
        for j,v in enumerate(row):
            sheet.write(i,j,v)
    book.save(out)
    return out.getvalue()

def scanned(png):
    import pymupdf
    with pymupdf.open() as doc:
        page=doc.new_page(width=450,height=252)
        page.insert_image(page.rect,stream=png)
        return doc.tobytes()
