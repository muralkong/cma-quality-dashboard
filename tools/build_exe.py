"""Run on the target OS; Windows exe build is intended for GitHub Actions."""
from pathlib import Path
import argparse
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
APP_NAME='cma-quality-dashboard'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    command=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--console','--name',APP_NAME]
    for name in ['data','sample_data','samples','config','configs']:
        if (ROOT/name).exists(): command += ['--add-data',str(ROOT/name)+':'+name]
    for pattern in ['*.json','*.csv']:
        for path in ROOT.glob(pattern): command += ['--add-data',str(path)+':.']
    command += [str(ROOT/'app.py')]
    if args.dry_run:
        print(command)
        return
    subprocess.run(command,cwd=ROOT,check=True)
    launcher='@echo off\nsetlocal\ncd /d "%~dp0"\n"'+APP_NAME+'.exe" --demo --output output\nif errorlevel 1 (\n  pause\n  exit /b 1\n)\nstart "" "%CD%\\output\\report.html"\npause\n'
    (ROOT/'dist/run_demo_windows.bat').write_text(launcher,encoding='utf-8',newline='\r\n')

if __name__=='__main__': main()
