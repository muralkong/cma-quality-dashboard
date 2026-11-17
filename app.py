#!/usr/bin/env python3
"""A local, reproducible SQLite pack traceability and quality dashboard."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, date
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from reporting import bar_chart, cards, document, esc, table

REQUIRED_STAGES=('assembly','weld','eol')
STAGE_NAMES={'assembly':'조립 검사','weld':'용접 검사','eol':'최종 검사'}
SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE cells (
    cell_id TEXT PRIMARY KEY,
    lot_id TEXT NOT NULL,
    received_at TEXT NOT NULL,
    ocv_v REAL NOT NULL CHECK(ocv_v>0),
    ac_mohm REAL NOT NULL CHECK(ac_mohm>0)
);
CREATE TABLE packs (
    pack_id TEXT PRIMARY KEY,
    built_at TEXT NOT NULL,
    model TEXT NOT NULL
);
CREATE TABLE pack_cells (
    pack_id TEXT NOT NULL REFERENCES packs(pack_id),
    cell_id TEXT NOT NULL UNIQUE REFERENCES cells(cell_id),
    position INTEGER NOT NULL CHECK(position>0),
    PRIMARY KEY(pack_id, position)
);
CREATE TABLE inspections (
    inspection_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pack_id TEXT NOT NULL REFERENCES packs(pack_id),
    stage TEXT NOT NULL CHECK(stage IN ('assembly','weld','eol')),
    attempt_no INTEGER NOT NULL CHECK(attempt_no>0),
    inspected_at TEXT NOT NULL,
    result TEXT NOT NULL CHECK(result IN ('PASS','FAIL')),
    defect_code TEXT,
    measurement_value REAL,
    measurement_unit TEXT,
    UNIQUE(pack_id,stage,attempt_no),
    CHECK((result='PASS' AND defect_code IS NULL) OR (result='FAIL' AND defect_code IS NOT NULL))
);
CREATE INDEX idx_packs_built_at ON packs(built_at);
CREATE INDEX idx_inspections_pack_stage ON inspections(pack_id,stage,attempt_no);
'''


def initialize_database(path):
    path=Path(path)
    if path.exists():
        raise ValueError(f'Database already exists: {path}; choose a new output path')
    path.parent.mkdir(parents=True,exist_ok=True)
    connection=sqlite3.connect(path)
    connection.executescript(SCHEMA)
    return connection


def seed_demo(path, replace=False):
    path=Path(path)
    if replace and path.exists():path.unlink()
    connection=initialize_database(path)
    with connection:
        for index in range(24):
            pack_id=f'PACK-{index+1:04d}'
            built=datetime(2026,1,12+index//8,9,index%8*6)
            connection.execute('INSERT INTO packs VALUES (?,?,?)',(pack_id,built.isoformat(timespec='seconds'),'DEMO-6CELL'))
            for position in range(1,7):
                cell_index=index*6+position
                cell_id=f'CELL-{cell_index:05d}'
                connection.execute('INSERT INTO cells VALUES (?,?,?,?,?)',(cell_id,f'LOT-{1+(cell_index-1)//48:02d}','2026-01-10T08:00:00',round(3.27+(cell_index%9)*.002,4),round(1.45+(cell_index%7)*.03,3)))
                connection.execute('INSERT INTO pack_cells VALUES (?,?,?)',(pack_id,cell_id,position))
            stages=REQUIRED_STAGES if index<22 else REQUIRED_STAGES[:2]
            for stage_index,stage in enumerate(stages):
                failed=(stage=='weld' and index in (2,7,15,19)) or (stage=='assembly' and index==5) or (stage=='eol' and index in (11,18))
                defect={'assembly':'MISSING_INSULATION','weld':'WELD_RESISTANCE_HIGH','eol':'VOLTAGE_DEVIATION'}[stage] if failed else None
                measurement=round((2.8 if failed else 1.3)+index*.007,3) if stage=='weld' else None
                inspected=built+timedelta(minutes=2+stage_index*5)
                connection.execute('INSERT INTO inspections(pack_id,stage,attempt_no,inspected_at,result,defect_code,measurement_value,measurement_unit) VALUES (?,?,?,?,?,?,?,?)',(pack_id,stage,1,inspected.isoformat(timespec='seconds'),'FAIL' if failed else 'PASS',defect,measurement,'mOhm' if stage=='weld' else None))
                if failed and index not in (18,19):
                    connection.execute('INSERT INTO inspections(pack_id,stage,attempt_no,inspected_at,result,defect_code,measurement_value,measurement_unit) VALUES (?,?,?,?,?,?,?,?)',(pack_id,stage,2,(inspected+timedelta(minutes=45)).isoformat(timespec='seconds'),'PASS',None,1.45 if stage=='weld' else None,'mOhm' if stage=='weld' else None))
    connection.close()
    return path


def open_read_only(path):
    path=Path(path).resolve()
    if not path.is_file():raise ValueError(f'Database does not exist: {path}')
    connection=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    connection.row_factory=sqlite3.Row
    missing={'cells','packs','pack_cells','inspections'}-{row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if missing:
        connection.close();raise ValueError('Missing tables: '+', '.join(sorted(missing)))
    return connection


def date_arg(value):
    if value is None:return None
    try:return date.fromisoformat(value)
    except (ValueError,TypeError) as exc:raise ValueError('Dates must use YYYY-MM-DD') from exc


def percentage(numerator,denominator):
    return round(100*numerator/denominator,4) if denominator else None


def summarize(connection,start=None,end=None):
    start_date,end_date=date_arg(start),date_arg(end)
    if start_date and end_date and start_date>end_date:
        raise ValueError('Start date must not be later than end date')
    clauses=[];parameters=[]
    if start_date:clauses.append('substr(built_at,1,10)>=?');parameters.append(start_date.isoformat())
    if end_date:clauses.append('substr(built_at,1,10)<=?');parameters.append(end_date.isoformat())
    query='SELECT * FROM packs'+(' WHERE '+' AND '.join(clauses) if clauses else '')+' ORDER BY built_at,pack_id'
    packs=[dict(row) for row in connection.execute(query,parameters)]
    pack_results=[];all_failures=[];stage_records={stage:[] for stage in REQUIRED_STAGES}
    for pack in packs:
        rows=[dict(row) for row in connection.execute('SELECT * FROM inspections WHERE pack_id=? ORDER BY stage,attempt_no,inspection_id',(pack['pack_id'],))]
        by_stage={stage:[row for row in rows if row['stage']==stage] for stage in REQUIRED_STAGES}
        complete=all(by_stage[stage] for stage in REQUIRED_STAGES)
        first_pass=complete and all(by_stage[stage][0]['result']=='PASS' for stage in REQUIRED_STAGES)
        latest_pass=complete and all(by_stage[stage][-1]['result']=='PASS' for stage in REQUIRED_STAGES)
        latest_failure=any(stage_rows and stage_rows[-1]['result']=='FAIL' for stage_rows in by_stage.values())
        state='PASS' if latest_pass else ('FAIL' if latest_failure else 'PENDING')
        # A failed existing stage is visible even if a later required stage is still missing.
        retried=any(len(stage_rows)>1 for stage_rows in by_stage.values())
        for stage,stage_rows in by_stage.items():
            if stage_rows:
                stage_records[stage].append({'pack_id':pack['pack_id'],'first':stage_rows[0]['result'],'latest':stage_rows[-1]['result'],'attempts':len(stage_rows)})
        all_failures.extend(row for row in rows if row['result']=='FAIL')
        cell_count=connection.execute('SELECT COUNT(*) FROM pack_cells WHERE pack_id=?',(pack['pack_id'],)).fetchone()[0]
        pack_results.append({**pack,'cell_count':cell_count,'complete':complete,'first_pass':first_pass,'latest_pass':latest_pass,'state':state,'retested':retried,
                             'inspection_count':len(rows),'missing_stages':[stage for stage in REQUIRED_STAGES if not by_stage[stage]],
                             'stages':{stage:{'first':items[0]['result'] if items else None,'latest':items[-1]['result'] if items else None,'attempts':len(items)} for stage,items in by_stage.items()}})
    completed=sum(pack['complete'] for pack in pack_results)
    first_pass=sum(pack['first_pass'] for pack in pack_results)
    final_pass=sum(pack['latest_pass'] for pack in pack_results)
    summary={'total_packs':len(pack_results),'completed_packs':completed,'pending_pipeline_packs':len(pack_results)-completed,
             'first_pass_packs':first_pass,'final_pass_packs':final_pass,'first_pass_yield_pct':percentage(first_pass,completed),'final_pass_yield_pct':percentage(final_pass,completed),
             'retested_packs':sum(pack['retested'] for pack in pack_results),'inspection_events':sum(pack['inspection_count'] for pack in pack_results),
             'failed_events':len(all_failures),'ever_failed_packs':len({row['pack_id'] for row in all_failures})}
    stage_summary=[]
    for stage,items in stage_records.items():
        first=sum(item['first']=='PASS' for item in items);latest=sum(item['latest']=='PASS' for item in items)
        stage_summary.append({'stage':stage,'inspected_packs':len(items),'first_pass_packs':first,'latest_pass_packs':latest,
                              'first_pass_yield_pct':percentage(first,len(items)),'latest_pass_yield_pct':percentage(latest,len(items)),
                              'inspection_events':sum(item['attempts'] for item in items)})
    defects=[]
    for code in sorted({row['defect_code'] for row in all_failures}):
        records=[row for row in all_failures if row['defect_code']==code]
        defects.append({'defect_code':code,'failed_events':len(records),'affected_packs':len({row['pack_id'] for row in records})})
    daily=[]
    for day in sorted({pack['built_at'][:10] for pack in pack_results}):
        items=[pack for pack in pack_results if pack['built_at'][:10]==day]
        total=sum(pack['complete'] for pack in items);first=sum(pack['first_pass'] for pack in items);latest=sum(pack['latest_pass'] for pack in items)
        daily.append({'day':day,'produced_packs':len(items),'completed_packs':total,'first_pass_packs':first,'final_pass_packs':latest,'first_pass_yield_pct':percentage(first,total),'final_pass_yield_pct':percentage(latest,total)})
    return {'summary':summary,'pack_summary':pack_results,'stage_summary':stage_summary,'defects':defects,'daily':daily,
            'definitions':{'required_stages':list(REQUIRED_STAGES),
                           'cohort':'Packs selected by built_at date, inclusive. All available inspection attempts of those packs are included; not an as-of historical snapshot.',
                           'completion':'At least one recorded result in each required stage.',
                           'first_pass_yield':'Packs with first result PASS in all required stages / completed packs.',
                           'final_pass_yield':'Packs with latest attempt PASS in all required stages / completed packs.',
                           'attempt_order':'First/latest use numeric attempt_no per pack and stage, not database row count or timestamp.',
                           'pending':'Packs with missing required stages are shown separately, never silently counted as passes.',
                           'defect_counts':'Failed events and unique affected packs are distinct measures.'},
            'filter':{'start':start,'end':end}}


def pack_trace(connection,pack_id):
    pack=connection.execute('SELECT * FROM packs WHERE pack_id=?',(pack_id,)).fetchone()
    if pack is None:raise ValueError(f'Pack not found: {pack_id}')
    cells=connection.execute('SELECT pc.position,c.* FROM pack_cells pc JOIN cells c ON pc.cell_id=c.cell_id WHERE pc.pack_id=? ORDER BY pc.position',(pack_id,))
    inspections=connection.execute('SELECT * FROM inspections WHERE pack_id=? ORDER BY inspected_at,inspection_id',(pack_id,))
    return {'pack':dict(pack),'cells':[dict(row) for row in cells],'inspections':[dict(row) for row in inspections]}


def pct(value):return '—' if value is None else f'{value:.1f}%'


def badge(value):
    style={'PASS':'','FAIL':' fail','PENDING':' pending'}.get(value,' pending')
    return f'<span class="badge{style}">{esc(value)}</span>'


def trace_filename(pack_id):
    slug=re.sub('[^A-Za-z0-9_-]','_',pack_id)[:65] or 'pack'
    return slug+'-'+hashlib.sha256(pack_id.encode()).hexdigest()[:8]+'.html'


def write_csv(path,rows,fields):
    with Path(path).open('w',newline='',encoding='utf-8-sig') as handle:
        writer=csv.DictWriter(handle,fieldnames=fields,extrasaction='ignore')
        writer.writeheader();writer.writerows(rows)


def write_outputs(connection,result,output,synthetic):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    (output/'packs').mkdir(exist_ok=True)
    result['data_origin']='Synthetic manufacturing demonstration; no real production or customer records.' if synthetic else 'User-supplied SQLite database; source not independently verified.'
    (output/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    write_csv(output/'pack_summary.csv',result['pack_summary'],['pack_id','built_at','model','cell_count','complete','first_pass','latest_pass','state','retested','inspection_count'])
    write_csv(output/'stage_summary.csv',result['stage_summary'],['stage','inspected_packs','first_pass_packs','latest_pass_packs','first_pass_yield_pct','latest_pass_yield_pct','inspection_events'])
    write_csv(output/'defects.csv',result['defects'],['defect_code','failed_events','affected_packs'])
    write_csv(output/'daily.csv',result['daily'],['day','produced_packs','completed_packs','first_pass_packs','final_pass_packs','first_pass_yield_pct','final_pass_yield_pct'])
    for pack in result['pack_summary']:
        trace=pack_trace(connection,pack['pack_id'])
        body='<p><a href="../report.html">← 전체 품질 현황</a></p>'+cards([('현재 판정',pack['state'],'공정별 최종 시도 결과'),('구성 셀',pack['cell_count'],'셀 식별번호로 역추적'),('검사 기록',pack['inspection_count'],'재검사 포함 이벤트 수')])
        body+='<section><h2>팩 정보</h2>'+table(['항목','값'],trace['pack'].items())+'</section>'
        body+='<section><h2>구성 셀과 입고 이력</h2>'+table(['위치','셀 ID','입고 LOT','입고일','OCV (V)','AC 저항 (mΩ)'],[(cell['position'],cell['cell_id'],cell['lot_id'],cell['received_at'],cell['ocv_v'],cell['ac_mohm']) for cell in trace['cells']])+'</section>'
        body+='<section><h2>검사·재검사 이력</h2>'+table(['시각','공정','시도','결과','불량 코드','측정값'],[(row['inspected_at'],STAGE_NAMES.get(row['stage'],row['stage']),row['attempt_no'],badge(row['result']),row['defect_code'] or '—',f'{row["measurement_value"]} {row["measurement_unit"]}' if row['measurement_value'] is not None else '—') for row in trace['inspections']],raw_columns=(3,))+'</section>'
        if pack['missing_stages']:
            body+='<p class="note warn">미완료 공정: '+esc(', '.join(pack['missing_stages']))+'</p>'
        body+='<p class="small">'+esc(result['data_origin'])+'</p>'
        (output/'packs'/trace_filename(pack['pack_id'])).write_text(document('팩 상세 이력 · '+pack['pack_id'],'셀 식별번호와 공정별 검사 기록의 연결',body),encoding='utf-8')
    stats=result['summary']
    body='<p class="note">'+esc(result['data_origin'])+' · 생산일 기준으로 팩을 선택하고 해당 팩의 전체 검사 이력을 집계합니다.</p>'
    body+=cards([('등록 생산량',stats['total_packs'],'고유 팩 수'),('검사 공정 완료',stats['completed_packs'],f'미완료 {stats["pending_pipeline_packs"]}개 별도'),('첫 통과율',pct(stats['first_pass_yield_pct']),f'{stats["first_pass_packs"]} / {stats["completed_packs"]}개'),('최종 통과율',pct(stats['final_pass_yield_pct']),f'{stats["final_pass_packs"]} / {stats["completed_packs"]}개'),('재검사 대상',stats['retested_packs'],'고유 팩 수')])
    body+='<section><h2>수율의 분모와 재검사 처리</h2><p>분모는 조립·용접·최종 검사 결과가 모두 한 번 이상 기록된 <strong>고유 팩 수</strong>입니다. 첫 통과율은 각 공정의 첫 시도가 모두 PASS인 팩, 최종 통과율은 각 공정의 마지막 시도가 모두 PASS인 팩을 셉니다. 검사 이벤트 수를 생산량으로 사용하지 않습니다.</p><p class="small">완료는 검사 결과가 존재한다는 뜻이며 모든 공정 합격을 뜻하지 않습니다. 날짜 필터는 생산일 기준이며 당시 시점의 수율을 복원하는 기능은 아닙니다.</p></section>'
    body+='<section><h2>공정별 현황</h2>'+table(['공정','검사한 팩','검사 이벤트','첫 합격','최종 합격','첫 통과율','최종 통과율'],[(STAGE_NAMES[row['stage']],row['inspected_packs'],row['inspection_events'],row['first_pass_packs'],row['latest_pass_packs'],pct(row['first_pass_yield_pct']),pct(row['latest_pass_yield_pct'])) for row in result['stage_summary']])+'</section>'
    body+='<section><h2>불량 유형별 영향 팩</h2>'+bar_chart([(row['defect_code'],row['affected_packs']) for row in result['defects']],unit='팩')+table(['불량 코드','실패 검사 이벤트','영향받은 고유 팩'],[(row['defect_code'],row['failed_events'],row['affected_packs']) for row in result['defects']])+'</section>'
    body+='<section><h2>생산일별 현황</h2>'+table(['생산일','생산량','검사 완료','첫 합격','최종 합격','첫 통과율','최종 통과율'],[(row['day'],row['produced_packs'],row['completed_packs'],row['first_pass_packs'],row['final_pass_packs'],pct(row['first_pass_yield_pct']),pct(row['final_pass_yield_pct'])) for row in result['daily']])+'</section>'
    body+='<section><h2>팩 검색과 상세 이력</h2><p><input id="pack-search" aria-label="팩 ID 또는 상태 검색" placeholder="팩 ID, 생산일, PASS/FAIL/PENDING 검색"></p><div id="pack-table">'+table(['팩 ID','생산일','구성 셀','검사 이벤트','현재 판정','첫 통과','재검사'],[(f'<a href="packs/{trace_filename(pack["pack_id"])}">{esc(pack["pack_id"])}</a>',pack['built_at'],pack['cell_count'],pack['inspection_count'],badge(pack['state']),'PASS' if pack['first_pass'] else ('FAIL' if pack['complete'] else '미완료'),'있음' if pack['retested'] else '없음') for pack in result['pack_summary']],raw_columns=(0,4))+'</div></section>'
    body+='<section><h2>분석 데이터</h2><p><a href="pack_summary.csv">팩별 CSV</a> · <a href="stage_summary.csv">공정별 CSV</a> · <a href="defects.csv">불량 CSV</a> · <a href="daily.csv">일별 CSV</a> · <a href="results.json">전체 JSON</a></p></section>'
    body+='<script>document.getElementById("pack-search").addEventListener("input",function(){const q=this.value.toLowerCase();document.querySelectorAll("#pack-table tbody tr").forEach(r=>r.style.display=r.textContent.toLowerCase().includes(q)?"":"none");});</script>'
    (output/'report.html').write_text(document('CMA 생산 품질·검사이력','SQLite 기반 셀–팩 추적성 · 고유 팩 기준 수율 · 재검사 이력',body),encoding='utf-8')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo',action='store_true',help='Build deterministic synthetic manufacturing data (default without --database)')
    parser.add_argument('--database',type=Path,help='Existing database with the documented schema, opened read-only')
    parser.add_argument('--start',help='Inclusive production start date, YYYY-MM-DD')
    parser.add_argument('--end',help='Inclusive production end date, YYYY-MM-DD')
    parser.add_argument('--output',type=Path,default=Path('output'))
    args=parser.parse_args(argv)
    if args.demo and args.database:parser.error('--demo and --database are mutually exclusive')
    try:
        args.output.mkdir(parents=True,exist_ok=True)
        synthetic=args.database is None
        db_path=seed_demo(args.output/'demo_quality.sqlite',replace=True) if synthetic else args.database
        connection=open_read_only(db_path)
        try:
            result=summarize(connection,args.start,args.end)
            write_outputs(connection,result,args.output,synthetic)
        finally:connection.close()
    except (OSError,ValueError,sqlite3.Error) as exc:
        parser.exit(2,f'Error: {exc}\n')
    print(f'Report: {(args.output/"report.html").resolve()}')
    print(json.dumps(result['summary'],ensure_ascii=False))
    return 0


if __name__=='__main__':raise SystemExit(main())
