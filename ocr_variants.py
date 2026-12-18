"""Compare large-letter preprocessing against the original at native resolution."""
import io,json,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
from pipeline import ocr,parse

def baseline(im):
    buf=io.BytesIO()
    ImageOps.autocontrast(im.convert('L')).save(buf,'PNG')
    return subprocess.run(['tesseract','stdin','stdout','--psm','6'],input=buf.getvalue(),
        capture_output=True,timeout=90,check=True).stdout.decode()

def compare():
    rows=[]
    for name in ('Arial','Verdana','Courier New','Times New Roman','Trebuchet MS'):
        font=ImageFont.truetype('/System/Library/Fonts/Supplemental/'+name+'.ttf',42)
        for expected in ('BILL00732','A00432','MK42731','Q2088','PO90210','ROO51','ABC0654','INV00903'):
            im=Image.new('L',(1250,400),255)
            ImageDraw.Draw(im).multiline_text((40,30),f'Invoice Number: {expected}\nSupplier: Willow\nTax: 12\nTotal: 132',font=font,fill=0,spacing=15)
            buf=io.BytesIO()
            im.save(buf,'JPEG',quality=80)
            buf.seek(0)
            with Image.open(buf) as scan:
                rows.append(dict(font=name,expected=expected,original=parse(baseline(scan))['invoice_number'],revised=parse(ocr(scan))['invoice_number']))
    Path('ocr-variants.json').write_text(json.dumps(rows,indent=2))
    for key in ['original','revised']:
        print(key,sum(r[key]==r['expected'] for r in rows),'/',len(rows))
if __name__=='__main__': compare()
