# CMA 생산 품질·검사이력 대시보드

<!-- generated-demo-preview -->
![실행 결과 미리보기](docs/preview.svg)

**실행 결과:** [예제 보고서](examples/demo/report.html) · **실행/EXE 빌드:** [BUILDING.md](BUILDING.md)

보고서는 저장소를 내려받은 뒤 브라우저로 열면 됩니다. 그림은 포함된 합성 데이터 또는 설계 예제의 실제 계산 결과입니다.
<!-- end-generated-demo-preview -->

셀 식별번호와 팩 구성, 조립·용접·최종 검사 이력을 SQLite로 연결하는 **로컬 품질 분석 프로젝트**입니다. 합성 생산 데이터로 수율·재검사·불량 유형·팩별 역추적을 재현합니다.

## 실행

Python 3.10 이상이 필요하고 추가 패키지는 없습니다. `sqlite3`는 Python 표준 라이브러리입니다.

```bash
python app.py --demo --output output
python -m unittest discover -s tests -v
```

`output/report.html`을 브라우저에서 여십시오. 팩 ID를 클릭하면 구성 셀의 입고 LOT, OCV/저항, 공정별 검사·재검사 이력이 나옵니다. 검색창은 팩 ID·날짜·판정을 필터링합니다. 웹 서버나 외부 CDN은 사용하지 않습니다.

```bash
python app.py --database sample_data/demo_quality.sqlite --start 2026-01-12 --end 2026-01-13 --output selected
```

`--database`는 기존 데이터베이스를 **읽기 전용**으로 엽니다. 외부 데이터는 아래 스키마와 호환되어야 합니다. `--demo`는 지정한 출력 디렉터리의 `demo_quality.sqlite`를 재생성합니다.

## 데이터 모델

| 테이블 | 주요 내용 |
|---|---|
| `cells` | cell_id, lot_id, received_at, ocv_v, ac_mohm |
| `packs` | pack_id, built_at, model |
| `pack_cells` | pack_id, cell_id, position; 한 셀은 한 팩에만 할당 |
| `inspections` | pack_id, stage, attempt_no, inspected_at, PASS/FAIL, defect_code, 측정값·단위 |

DDL 전체는 `schema.sql`과 `app.py`의 `SCHEMA`에 포함됩니다. 팩·셀 키와 외래키, 중복 검사 시도 방지, 합격/불량 코드 일관성 제약을 둡니다. 필수 검사 공정은 `assembly`, `weld`, `eol`입니다.

## 수율 계산 정의

**생산량은 고유 팩 수**입니다. 재검사 이벤트가 늘어도 생산량이 늘지 않습니다.

- 검사 공정 완료 팩: 필수 3공정에 결과가 각각 1회 이상 있는 팩. 검사 완료가 합격을 뜻하지는 않습니다.
- 첫 통과율: 각 공정의 첫 시도가 모두 PASS인 팩 / 검사 공정 완료 팩.
- 최종 통과율: 각 공정의 마지막 시도가 모두 PASS인 팩 / 검사 공정 완료 팩.
- 첫/마지막 시도는 공정별 `attempt_no` 순서입니다. 기록 삽입 순서가 아닙니다.
- 필수 공정이 없는 팩은 미완료로 따로 표시하고 수율 분모에서 제외합니다. 기존 공정의 최종 실패가 있으면 FAIL 상태를 우선 표시합니다.
- 불량별 실패 이벤트 수와 영향을 받은 고유 팩 수를 구분합니다.

날짜 필터는 `built_at`의 날짜를 양끝 포함으로 선택하는 **생산 코호트 필터**입니다. 선택된 팩의 모든 검사 기록을 사용하므로 과거 특정 시점의 수율 스냅샷을 복원하는 기능은 아닙니다.

## 합성 데모의 확인 가능한 결과

| 지표 | 값 |
|---|---:|
| 등록 팩 / 구성 셀 | 24 / 144 |
| 검사 공정 완료 / 미완료 | 22 / 2 |
| 첫 통과 팩 | 15 |
| 최종 통과 팩 | 20 |
| 첫 통과율 | 15 / 22 = 68.1818% |
| 최종 통과율 | 20 / 22 = 90.9091% |
| 재검사 팩 | 5 |

2026-01-12~14 날짜와 모든 식별번호·측정값은 생성한 예제이며 실제 생산 성과가 아닙니다. 첫 검사에서 실패한 7개 중 5개는 재검사에 합격하고 2개는 실패 상태로 남습니다. 다른 2개는 최종 검사 기록이 없습니다.

## 결과 파일과 검증

`report.html`, `packs/*.html`, 팩·공정·불량·일별 CSV, `results.json`을 출력합니다. 데모 모드에서는 DB도 출력합니다. 상세 HTML 링크를 유지하려면 보고서 디렉터리 전체를 함께 이동하십시오.

테스트는 재검사에 따른 분모 중복 방지, 첫/최종 결과 분리, 미완료 팩 처리, 시도 번호 순서, 날짜 포함 범위, 셀 LOT 조인, 중복 셀 할당 제약과 읽기 전용 접근을 확인합니다. MES/PLC 직접 연결, 사용자 인증, 동시 입력·승인, 감사 추적은 구현 범위 밖이며 실제 생산 시스템으로 운영 검증한 결과가 아닙니다.

## 자동 검증과 Windows 실행 파일

`main`에 push하면 [Linux 시험·데모](https://github.com/muralkong/cma-quality-dashboard/actions/workflows/test.yml)와 [Windows EXE 빌드](https://github.com/muralkong/cma-quality-dashboard/actions/workflows/windows-exe.yml)가 실행됩니다. Windows 워크플로는 단위시험 → EXE 빌드 → EXE 명령줄 데모 실행을 거칩니다. 실제 성공 여부는 해당 Actions 실행 결과에서 확인합니다.

성공한 Windows 실행의 **Artifacts**에서 `cma-quality-dashboard-windows` ZIP을 내려받아 전체를 압축 해제하고 `dist/run_demo_windows.bat`을 실행합니다. 결과물 보관 기간은 14일이며, 소스 실행과 직접 재빌드 방법은 [BUILDING.md](BUILDING.md)에 있습니다.
