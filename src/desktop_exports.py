"""Public exports from installed code. Wallet/private-key exports are excluded."""
import base64,io,json,os,re,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def source_zip():
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
        for folder in ('src','web','wallet','packaging'):
            for file in sorted((ROOT/folder).rglob('*')):
                if file.is_file() and '__pycache__' not in file.parts and file.suffix!='.pyc':archive.write(file,str(file.relative_to(ROOT)))
        docs=ROOT if (ROOT/'LICENSE.txt').exists() else Path('/usr/share/doc/wallaby-agent')
        for file in sorted(docs.glob('*')):
            if file.is_file() and (file.suffix in ('.md','.txt') or file.name.endswith('_LICENSE')):archive.write(file,file.name)
    return output.getvalue()

def report_html(report):
    if not isinstance(report,dict) or not report.get('financial_year'):raise ValueError('Open a completed CGT report first.')
    template=(ROOT/'wallet/index.html').read_text()
    scripts=re.findall(r'<script src="/assets/([^"/]+)"[^>]*></script>',template)
    scripts=[name for name in scripts if name not in ('desktop.js','desktop_fetch.js','opaque.js')]
    template=re.sub(r'<script\b[^>]*>.*?</script>','',template,flags=re.S)
    css='\n'.join((ROOT/'wallet/assets'/name).read_text() for name in ('style.css','mempool_blocks.css'))
    template=re.sub(r'<link rel="stylesheet"[^>]+>','',template)
    template=template.replace('</head>','<style>'+css+'</style></head>')
    raw=json.dumps(report,ensure_ascii=True).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    code='\n'.join((ROOT/'wallet/assets'/name).read_text() for name in scripts)
    return template.replace('</body>','<script id="report-data" type="application/json">'+raw+'</script><script>'+code+'</script></body>').encode()

def save(filename,raw):
    if not isinstance(filename,str) or not re.fullmatch(r'[A-Za-z0-9_. -]{1,160}',filename) or Path(filename).suffix.lower() not in ('.html','.json','.txt','.log','.csv','.psbt','.7z','.zip'):raise ValueError('Unsupported public export filename.')
    if not isinstance(raw,bytes) or len(raw)>64*1024*1024:raise ValueError('Public export exceeds its size limit.')
    from agent_rpc import PRIVATE
    if PRIVATE.search(raw.decode('utf-8',errors='ignore')):raise ValueError('Private key material is not permitted in a public export.')
    result=subprocess.run(['kdialog','--title','Wallaby Wallet — Save file','--getsavefilename',str(Path.home()/'Documents'/filename)],capture_output=True,text=True,timeout=300)
    if result.returncode or not result.stdout.strip():return {'saved':False,'cancelled':True}
    path=Path(result.stdout.strip())
    if not path.is_absolute() or path.is_symlink():raise ValueError('Choose an absolute destination without a symbolic link.')
    if path.exists():
        confirmation=subprocess.run(['kdialog','--title','Wallaby Wallet — Replace file','--warningyesno','Replace the existing file “'+path.name+'”?'],timeout=300)
        if confirmation.returncode:return {'saved':False,'cancelled':True}
    import tempfile
    fd,temp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as handle:handle.write(raw);handle.flush();os.fsync(handle.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    return {'saved':True}
