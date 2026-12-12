#!/usr/bin/python3
"""Export the local Desktop and verify every installed source file."""
import argparse,hashlib,io,json,shutil,subprocess,sys,tarfile,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from desktop_version import BUILD, BUILD_LABEL, MAJOR, PACKAGE_VERSION

RELEASE_NAME=f'Wallaby_Wallet_Desktop_V{MAJOR}_Build{BUILD}'

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
 subprocess.run(['python3',str(ROOT/'packaging/build.py')],check=True)
 deb=next((ROOT/'dist').glob(f'wallaby-wallet-desktop_{PACKAGE_VERSION}_*.deb'));checked=0
 with tempfile.TemporaryDirectory(prefix='wallaby-desktop-package-') as folder:
  subprocess.run(['dpkg-deb','-x',str(deb),folder],check=True);installed=Path(folder)/'usr/lib/wallaby-agent'
  for tree in ('src','web','wallet','packaging'):
   for file in sorted((ROOT/tree).rglob('*')):
    if not file.is_file() or '__pycache__' in file.parts or file.suffix=='.pyc':continue
    if file.read_bytes()!=(installed/file.relative_to(ROOT)).read_bytes():raise ValueError('Packaged source differs: '+str(file))
    checked+=1
 with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['dpkg-deb','--fsys-tarfile',str(deb)]))) as archive:
  for member in archive:
   if member.uid or member.gid or member.mode&0o022:raise ValueError('Unsafe package ownership/mode: '+member.name)
 if subprocess.check_output(['dpkg-deb','-f',str(deb),'Version'],text=True).strip()!=PACKAGE_VERSION:raise ValueError('Wrong desktop package version.')
 shutil.copy2(deb,out/deb.name)
 source=out/f'{RELEASE_NAME}_Source.zip'
 with zipfile.ZipFile(source,'w',zipfile.ZIP_DEFLATED) as archive:
  for file in sorted(ROOT.rglob('*')):
   rel=file.relative_to(ROOT)
   if not file.is_file() or any(p in rel.parts for p in ('build','dist','__pycache__','.git','.agents','.aws','.codex')) or file.suffix=='.pyc':continue
   archive.write(file,f'{RELEASE_NAME}/{rel}')
 for name in ('README.md','CLIENT_PROTOCOL.txt','VALIDATION.md'):
  destination={'README.md':f'{RELEASE_NAME}_Readme.txt','CLIENT_PROTOCOL.txt':f'{RELEASE_NAME}_Server_Protocol.txt','VALIDATION.md':f'{RELEASE_NAME}_Validation.txt'}[name]
  shutil.copy2(ROOT/name,out/destination)
 files=[deb.name,source.name]
 (out/'SHA256SUMS.txt').write_text(''.join(hashlib.sha256((out/name).read_bytes()).hexdigest()+'  '+name+'\n' for name in files))
 result={'product':'Wallaby Wallet Desktop','version':PACKAGE_VERSION,'label':BUILD_LABEL,'installed_source_files_verified':checked,'installer_bytes':deb.stat().st_size,'agent_source_baseline':105,'wallet_server_assets_baseline':31,'github_changes':False}
 (out/f'{RELEASE_NAME}_Verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
