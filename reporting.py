"""Small, dependency-free, local HTML/SVG reporting helpers."""
from __future__ import annotations

import html
import math


def esc(value):
    return html.escape(str(value), quote=True)


def document(title, subtitle, content):
    return """<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>""" + esc(title) + """</title><style>
:root{--ink:#163047;--muted:#5c7183;--blue:#1769d2;--teal:#007e80;--line:#dce6ee;--bg:#f2f6fa}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 system-ui,-apple-system,'Malgun Gothic',sans-serif}
header{background:#102b43;color:#fff;padding:38px max(24px,calc((100vw - 1160px)/2)) 32px;border-bottom:5px solid #31c4c6}
header .eyebrow{font-size:12px;letter-spacing:2px;color:#8edcdf;font-weight:700}h1{font-size:30px;line-height:1.3;margin:12px 0}header p{color:#c7d9e8;max-width:950px;margin:0}
main{max-width:1208px;margin:auto;padding:26px 24px 48px}section{background:white;border:1px solid var(--line);border-radius:12px;padding:24px;margin:20px 0;box-shadow:0 4px 16px #12334504}
h2{font-size:20px;margin:0 0 14px}h3{font-size:16px;margin:20px 0 10px}p{margin:8px 0 16px}.note{border-left:4px solid #20a4a9;background:#edf8f8;padding:12px 16px;color:#315e66}.warn{border-color:#d79624;background:#fff8eb;color:#77551a}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:0 0 24px}.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:18px}.card .label{color:var(--muted);font-size:12px;font-weight:700}.card .value{font-size:27px;line-height:1.3;font-weight:750;margin:6px 0}.card .detail{font-size:12px;color:var(--muted)}
.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;font-size:13px;text-align:left}th{background:#eef4f8;color:#38546b;white-space:nowrap}th,td{border-bottom:1px solid #e5edf3;padding:10px 12px;vertical-align:top}tbody tr:hover{background:#f7fbfd}code{background:#edf3f7;border-radius:4px;padding:2px 5px;color:#34536e}a{color:var(--blue)}.badge{font-size:12px;display:inline-block;padding:3px 10px;border-radius:20px;background:#e5f5ed;color:#147347}.fail{background:#ffedef;color:#b53946}.pending{background:#fff3dc;color:#9b6b10}
svg{font-family:system-ui,'Malgun Gothic',sans-serif;max-width:100%;height:auto}.chart{overflow:auto}.chart svg{min-width:600px}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:20px}.mono{font-family:ui-monospace,monospace}.small{font-size:12px;color:var(--muted)}input{border:1px solid #cbd9e4;padding:10px 12px;border-radius:6px;width:min(100%,390px);font:inherit}footer{color:#6f8495;font-size:12px;margin-top:26px}
@media(max-width:700px){header{padding:26px 20px}h1{font-size:24px}main{padding:18px 12px}section{padding:16px}.grid2{grid-template-columns:1fr}.cards{grid-template-columns:1fr 1fr}}
</style></head><body><header><div class="eyebrow">ENGINEERING PORTFOLIO · REPRODUCIBLE DEMO</div><h1>""" + esc(title) + "</h1><p>" + esc(subtitle) + "</p></header><main>" + content + "<footer>실측 여부와 계산 가정은 각 프로젝트 README와 결과 메타데이터에 명시되어 있습니다. 이 보고서는 외부 CDN 없이 표시됩니다.</footer></main></body></html>"


def cards(items):
    return '<div class="cards">' + ''.join('<div class="card"><div class="label">'+esc(label)+'</div><div class="value">'+esc(value)+'</div><div class="detail">'+esc(detail)+'</div></div>' for label,value,detail in items) + '</div>'


def table(headers, rows, raw_columns=()):
    result = '<div class="table-wrap"><table><thead><tr>' + ''.join('<th>'+esc(h)+'</th>' for h in headers) + '</tr></thead><tbody>'
    for row in rows:
        result += '<tr>' + ''.join('<td>'+ (str(v) if i in raw_columns else esc(v)) + '</td>' for i,v in enumerate(row)) + '</tr>'
    return result + '</tbody></table></div>'


def line_chart(series, y_label, x_label='Time (s)'):
    """series is a sequence of (label, [(x,y),...], color)."""
    valid = [(label, [(float(x),float(y)) for x,y in points if math.isfinite(x) and math.isfinite(y)], color) for label,points,color in series]
    all_points = [p for _,points,_ in valid for p in points]
    if not all_points:
        return '<p class="note">표시할 유효 데이터가 없습니다.</p>'
    xmin,xmax=min(x for x,_ in all_points),max(x for x,_ in all_points)
    ymin,ymax=min(y for _,y in all_points),max(y for _,y in all_points)
    dx=xmax-xmin or 1; dy=ymax-ymin or max(abs(ymin)*.1,1)
    ymin-=dy*.12; ymax+=dy*.12; dy=ymax-ymin
    w,h,left,right,top,bottom=1040,300,80,25,24,58
    pw,ph=w-left-right,h-top-bottom
    sx=lambda x:left+(x-xmin)/dx*pw
    sy=lambda y:top+(ymax-y)/dy*ph
    result=f'<div class="chart"><svg role="img" aria-label="{esc(y_label)}" viewBox="0 0 {w} {h}"><rect width="1040" height="300" fill="white"/>'
    for i in range(5):
        v=ymin+dy*i/4; yy=sy(v)
        result+=f'<path d="M {left} {yy:.2f} H {w-right}" stroke="#e3edf3"/><text x="{left-10}" y="{yy+4:.2f}" text-anchor="end" font-size="11" fill="#60778a">{v:.3g}</text>'
    for i in range(6):
        v=xmin+dx*i/5;xx=sx(v)
        result+=f'<text x="{xx:.2f}" y="{h-bottom+20}" text-anchor="middle" font-size="11" fill="#60778a">{v:.3g}</text>'
    for label,points,color in valid:
        xy=' '.join(f'{sx(x):.2f},{sy(y):.2f}' for x,y in points)
        result+=f'<polyline points="{xy}" fill="none" stroke="{esc(color)}" stroke-width="2.6"/>'
        if len(points)==1:
            result+=f'<circle cx="{sx(points[0][0]):.2f}" cy="{sy(points[0][1]):.2f}" r="4" fill="{esc(color)}"/>'
    result+=f'<text x="{left}" y="15" font-size="12" fill="#31566f">{esc(y_label)}</text><text x="{w/2}" y="{h-5}" text-anchor="middle" font-size="12" fill="#60778a">{esc(x_label)}</text></svg></div>'
    result+='<div class="small">'+' · '.join('<span style="color:'+esc(color)+'">● '+esc(label)+'</span>' for label,_,color in valid)+'</div>'
    return result


def bar_chart(items, unit='건'):
    if not items:
        return '<p class="note">표시할 데이터가 없습니다.</p>'
    width=1000; height=40+len(items)*38; maximum=max(float(v) for _,v in items) or 1
    result=f'<svg role="img" aria-label="{esc(unit)} comparison" viewBox="0 0 {width} {height}">'
    for i,(label,value) in enumerate(items):
        yy=14+i*38; length=640*float(value)/maximum
        result+=f'<text x="175" y="{yy+17}" text-anchor="end" font-size="13" fill="#38546b">{esc(label)}</text><rect x="190" y="{yy}" width="{length:.3f}" height="25" rx="4" fill="#167caa"/><text x="{200+length:.3f}" y="{yy+17}" font-size="13" fill="#38546b">{esc(value)} {esc(unit)}</text>'
    return result+'</svg>'
