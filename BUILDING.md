# 실행과 Windows EXE 빌드

## Windows에서 소스 실행

1. Python 3.10 이상 설치.
2. 이 저장소 폴더에서 `setup_windows.bat` 실행(가상환경 및 필요 패키지 설치).
3. `run_windows.bat` 실행. 데모 보고서가 브라우저에서 열립니다.

CLI에서 실제 파일을 입력하려면 `python app.py --help`와 README의 입력 형식을 확인하세요. 배치 파일은 데모 실행용입니다.

## GitHub에서 EXE 빌드

`main`에 push하면 [Build Windows executable](https://github.com/muralkong/cma-quality-dashboard/actions/workflows/windows-exe.yml)이 자동 실행됩니다. 같은 페이지의 **Run workflow**로 수동 실행할 수도 있습니다.

성공한 실행의 **Artifacts**에서 `cma-quality-dashboard-windows` ZIP을 내려받습니다. 전체를 압축 해제하고 `dist/run_demo_windows.bat`을 실행하면 EXE가 데모를 계산한 뒤 보고서를 엽니다. Windows 러너에서 단위시험과 EXE 명령줄 데모 실행을 모두 통과해야 결과물을 게시하며, 실제 성공 여부는 해당 실행 결과에서 확인합니다. 결과물은 14일 동안 보관합니다. 배치 파일 더블클릭과 브라우저 자동 열기는 CI의 명령줄 검증 범위에 포함되지 않습니다.

## Windows PC에서 직접 빌드

```powershell
python -m pip install -r requirements.txt
python -m pip install pyinstaller==6.22.3
python tools/build_exe.py
```

생성 파일은 `dist/`에 있습니다. EXE는 PC용 분석·시뮬레이션 프로그램입니다. 포함된 HDL/C/Arduino 소스를 장비에 업로드하거나 전력 회로를 구동하지 않습니다. 실행 시 `--demo --output output`을 줄 수 있고 기본 실행도 데모를 지원합니다.

PyInstaller는 대상 OS에서 빌드해야 합니다. 공식 참조: https://pyinstaller.org/en/stable/operating-mode.html
GitHub Actions: https://docs.github.com/en/actions/tutorials/build-and-test-code/python
