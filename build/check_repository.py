"""Offline consistency checks for the current source tree and packaged guide."""
import argparse
import re
from pathlib import Path
from urllib.parse import unquote,urlsplit

def check_guide(root):
    root=root.resolve()
    docs=[root/'README.md',root/'AUTHORS.md',root/'docs/AUDIT.md',
          root/'docs/CHANGELOG.md',root/'docs/COLLAUDO-HARDWARE.md',root/'docs/archive/README.md']
    count=0
    for doc in docs:
        text=doc.read_text(encoding='utf-8')
        for match in re.finditer(r'\]\(([^)\s]+)\)',text):
            url=urlsplit(match.group(1))
            if url.scheme or url.netloc or not url.path: continue
            target=(doc.parent/unquote(url.path)).resolve()
            if not target.is_relative_to(root) or not target.exists():
                raise RuntimeError(f'Broken relative documentation link: {doc.name}: {url.path}')
            count+=1
    print(f'PASS: {count} local documentation links')

def check_versions(root):
    def read(name): return (root/name).read_text(encoding='utf-8')
    match=re.search(r"^VERSION='(\d+\.\d+\.\d+)'$",read('middleware.py'),re.M)
    if not match: raise RuntimeError('Version missing in middleware.py')
    v=match.group(1)
    expected={
        'build/Installer.iss':[f'AppVersion={v}',f'OutputBaseFilename=UniversalPDFSign-{v}-Setup',f'VersionInfoVersion={v}.0'],
        'build/version_info.txt':[f"filevers=({v.replace('.',',')},0)",f"StringStruct('ProductVersion','{v}')"],
        'build/package_portable.py':[f"UniversalPDFSign-{v}-Portable",f"UniversalPDFSign-{v}-Setup.exe"],
        '.github/workflows/universal-pdf-sign.yml':[f"$tag = 'universal-pdf-sign-v{v}'",f'UniversalPDFSign-{v}-Setup.exe',f'UniversalPDFSign-{v}-Portable.zip'],
        'README.md':[f'{v} Full Edition'],
        'docs/CHANGELOG.md':[f'## {v}'],
    }
    for path,needles in expected.items():
        content=read(path)
        if any(s not in content for s in needles):
            raise RuntimeError(f'Version mismatch: {path} (expected {v})')
    print(f'PASS: version {v} consistent across source, packaging, workflow and guide')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--guide-root',type=Path)
    args=parser.parse_args()
    root=Path(__file__).resolve().parent.parent
    if args.guide_root:
        check_guide(args.guide_root)
    else:
        check_versions(root)
        check_guide(root)
