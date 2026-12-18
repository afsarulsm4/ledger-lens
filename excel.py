"""Read Excel workbooks without executing workbook code or formulas."""
from datetime import datetime,date
import posixpath,re,zipfile
from xml.etree import ElementTree as ET

def value(x):
    if isinstance(x,datetime): x=x.date()
    if isinstance(x,date): return x.isoformat()
    if isinstance(x,float) and x.is_integer(): return str(int(x))
    return x

def sheets(path):
    if path.suffix.lower()=='.xls':
        import xlrd
        book=xlrd.open_workbook(str(path),on_demand=True)
        def rows(sheet):
            for i in range(sheet.nrows):
                yield [value(xlrd.xldate_as_datetime(c.value,book.datemode) if c.ctype==xlrd.XL_CELL_DATE else
                       None if c.ctype==xlrd.XL_CELL_ERROR else c.value) for c in sheet.row(i)]
        try:
            for name in book.sheet_names():
                yield name,rows(book.sheet_by_name(name))
                book.unload_sheet(name)
        finally: book.release_resources()
        return
    with zipfile.ZipFile(path) as z:
        if len(z.infolist())>10000 or sum(i.file_size for i in z.infolist())>500000000:
            raise ValueError('Oversized workbook')
        try: import openpyxl
        except ImportError:
            yield from xml_sheets(z)
            return
    book=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        for sheet in book:
            yield sheet.title,([value(x) for x in row] for row in sheet.values)
    finally: book.close()

def xml_sheets(z):
    """Small OOXML fallback for plain text, numbers, shared strings and common date cells."""
    from datetime import timedelta
    def xml(path):
        if z.getinfo(path).file_size>32000000: raise ValueError('Sheet needs openpyxl')
        raw=z.read(path)
        if b'<!DOCTYPE' in raw or b'<!ENTITY' in raw: raise ValueError('Unsupported XML')
        return ET.fromstring(raw)
    def text(e): return ''.join(n.text or '' for n in e.iter() if n.tag.endswith('}t'))
    shared=[text(si) for si in xml('xl/sharedStrings.xml')] if 'xl/sharedStrings.xml' in z.namelist() else []
    workbook=xml('xl/workbook.xml')
    epoch=date(1904,1,1) if any(x.get('date1904') in ('true','1') for x in workbook) else date(1899,12,30)
    dates=set()
    if 'xl/styles.xml' in z.namelist():
        styles=xml('xl/styles.xml')
        formats={int(n.get('numFmtId')) for n in styles.findall('.//{*}numFmt') if re.search('[yd]',n.get('formatCode',''),re.I)}
        dates={i for i,n in enumerate(styles.findall('{*}cellXfs/{*}xf')) if int(n.get('numFmtId',0)) in formats|{14,15,16,17,22}}
    links={r.get('Id'):r.get('Target') for r in xml('xl/_rels/workbook.xml.rels') if r.get('TargetMode')!='External'}
    def rows(sheet):
        last=0
        for r in sheet.findall('{*}sheetData/{*}row'):
            num=int(r.get('r',last+1))
            if num>1048576: raise ValueError('Invalid row')
            for _ in range(last+1,num): yield []
            last=num
            row=[]
            for c in r.findall('{*}c'):
                col=0
                for x in re.match('[A-Z]+',c.get('r')).group(): col=col*26+ord(x)-64
                if col>16384: raise ValueError('Invalid column')
                row.extend([None]*(col-len(row)))
                t=c.get('t','n')
                v=c.findtext('{*}v')
                if t=='inlineStr': v=text(c)
                elif t=='s': v=shared[int(v)]
                elif t=='e': v=None
                elif t=='n' and v and int(c.get('s',0)) in dates: v=(epoch+timedelta(days=int(float(v)))).isoformat()
                row[col-1]=v
            yield row
    for sheet in workbook.findall('{*}sheets/{*}sheet'):
        target=links[next(v for k,v in sheet.attrib.items() if k.endswith('}id'))]
        path=posixpath.normpath(posixpath.join('xl',target)).lstrip('/')
        if not path.startswith('xl/worksheets/'): raise ValueError('Invalid sheet path')
        yield sheet.get('name'),rows(xml(path))
