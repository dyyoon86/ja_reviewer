# -*- coding: utf-8 -*-
r"""섹션4 인트로 — 스타일 "vote"(개표방송). `section4_intro.py build --style vote` 가 부른다.

2026-11-23 "인트로를 아예 색다른 스타일로" — 8회차 넘게 쓴 '심야 랭킹 방송'(검정+핑크,
section4_html.py)과 겹치는 게 없도록 판을 통째로 바꿨다. 랭킹 = 선거, 좋아요 = 득표.

  톤    밝은 남색 + 흰 패널 + 빨강 한 가지. 그레인·비네트 없음(뉴스 그래픽은 깨끗하다)
  프레임 좌상단 LIVE 버그 / 우상단 '개표율' 박스(4씬에서 10%씩 오르고 1위에서 99.9%에 멈춤)
         / 하단 후보 크롤(기호·품번이 계속 흐른다) — 0초부터 끝까지 유지
  자막  하단 흰 로어서드 박스(남색 글씨, 왼쪽 빨간 탭) — 와이프로 열린다

  1 신작 N편, 개표 시작     멀티뷰 3×3 월(빌드에서 ffmpeg 로 한 장 합성) + 가운데 '투표함' 카운터
  2 투표용지는 좋아요·싫어요  흰 투표용지(기호 = 품번 가나다순, 순위 아님) + 기표 도장이 차례로 찍힘
                            + 오른쪽 좋아요/싫어요/조회수 합계
  3 1위 득표 …              '출구조사 결과' 띠 + 1위 모자이크 + 도넛 득표율 게이지 + '기호 ?' 후보 카드
  4 10위부터 개표 순서대로   순위 카드가 넘어가며 '확정' 도장, 개표율 박스가 칸마다 오른다.
                            1위 카드는 품번을 가린다(본편 스포 방지)
  5 당선 확정까지 끝까지     1위 정지프레임(흐림) + '당선' 빨간 도장 슬램 → 화이트 플래시로 본편

대본 줄 수가 5가 아니면 앞에서부터 씬을 채우고 남는 씬은 건너뛴다.
HyperFrames 규칙은 section4_html 과 같다(등장 위주, 퇴장은 tl.set 하드 킬, 난수 금지).
"""
import subprocess
from pathlib import Path

from section4_html import chunk, hl

NAVY, NAVY2 = "#0b1d4d", "#06122f"
RED = "#e5232c"
REDT = "#ff8a8f"          # 남색 위 빨강(대비 보정, check 3:1)
WHITE = "#ffffff"
PAPER = "#f6f3ea"         # 투표용지 종이색
INK = "#0b1d4d"
GRAY = "#dde3ee"
FONT = '"Pretendard Variable", sans-serif'
DISP = '"Paperlogy", "Pretendard Variable", sans-serif'


# ────────────────────────────────────────────────────────── 소재: 멀티뷰 월

def prep_wall(assets, rows, sec=6.4, log=print):
    """B컷(1.2s)들을 타일마다 다른 순서로 이어 붙여 3×3 멀티뷰 한 장(1920×1080)을 만든다.
    영상 요소 36개를 띄우는 대신 mp4 한 개 — 렌더가 가볍고 타일끼리 프레임이 안 어긋난다."""
    cuts = [Path(assets).parent / r["cut_b"] for r in rows if r.get("cut_b")]
    cuts = [c for c in cuts if c.is_file()]
    if len(cuts) < 3:
        log("  [!] 멀티뷰: B컷이 3개 미만 — 월 생략")
        return None
    wd = Path(assets) / "cuts"
    dst = wd / "wall.mp4"
    tiles = []
    for k in range(9):
        seq = [cuts[(k * 4 + j) % len(cuts)] for j in range(6)]
        lst = wd / f"wall_t{k}.txt"
        lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in seq), encoding="utf-8")
        t = wd / f"wall_t{k}.mp4"
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                            "-i", str(lst), "-t", f"{sec}", "-an",
                            "-vf", "scale=640:360:force_original_aspect_ratio=increase,"
                                   "crop=640:360,setsar=1,fps=30",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                            "-pix_fmt", "yuv420p", str(t)])
        if r.returncode or not t.is_file():
            log(f"  [!] 멀티뷰 타일 {k} 실패")
            return None
        tiles.append(t)
    args = ["ffmpeg", "-y", "-v", "error"]
    for t in tiles:
        args += ["-i", str(t)]
    lay = "|".join(f"{(k % 3) * 640}_{(k // 3) * 360}" for k in range(9))
    args += ["-filter_complex", "".join(f"[{k}:v]" for k in range(9)) +
             f"xstack=inputs=9:layout={lay}[v]", "-map", "[v]", "-t", f"{sec}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
             str(dst)]
    if subprocess.run(args).returncode or not dst.is_file():
        log("  [!] 멀티뷰 합성 실패")
        return None
    for t in tiles:
        t.unlink(missing_ok=True)
    for f in wd.glob("wall_t*.txt"):
        f.unlink()
    log(f"  멀티뷰 월: {dst.name} ({sec:.1f}s, 3×3)")
    return "assets/cuts/wall.mp4"


# ────────────────────────────────────────────────────────── HTML

def _short_actress(a):
    a = (a or "").split(",")[0].strip()
    return a


def build(rows, lines, total, pool=500, has_audio=False, has_bgm=False,
          week="이번 주", wall=None, **_):
    rows = sorted(rows, key=lambda r: r["rank"])
    n = len(rows)
    desc = sorted(rows, key=lambda r: -r["rank"])           # 꼴찌 → 1위 (본편 순서)
    ballot = sorted(rows, key=lambda r: r["code"])           # 기호 = 품번 가나다순(순위 스포 방지)
    giho = {r["code"]: i + 1 for i, r in enumerate(ballot)}
    top1 = rows[0] if rows else {}
    t_l, t_d = int(top1.get("likes") or 0), int(top1.get("dislikes") or 0)
    pct = round(100.0 * t_l / max(1, t_l + t_d), 1)
    who = ("싫어요 <u>0표</u> — 만장일치" if t_d == 0 else
           "반대표 <u>딱 1표</u>, 누구죠?" if t_d == 1 else
           f"반대표도 <u>{t_d}표</u> — 그래도 압승" if pct >= 85 else
           f"반대표 <u>{t_d}표</u> — 접전")
    likes = sum(int(r.get("likes") or 0) for r in rows)
    dis = sum(int(r.get("dislikes") or 0) for r in rows)
    views = sum(int(r.get("views") or 0) for r in rows)
    dur = round(total + 0.8, 2)

    def win(i):
        ln = lines[i - 1]
        st = max(0.0, ln["start"] - 0.3)
        en = ln["start"] + ln["dur"] + 0.35
        if i < len(lines):
            en = max(en, lines[i]["start"])
        return round(st, 2), round(en - st, 2)

    s = [win(i) for i in range(1, len(lines) + 1)]
    if s:
        s[-1] = (s[-1][0], round(dur - s[-1][0], 2))     # 마지막 씬은 끝까지 붙든다
    S = lambda k: s[k] if k < len(s) else None          # noqa: E731

    def vid(eid, src, st, d, track, cls, mstart=0.0, style=""):
        return (f'    <video id="{eid}" class="clip cutv {cls}" data-start="{round(st, 3)}" '
                f'data-duration="{round(d, 3)}" data-media-start="{round(mstart, 3)}" '
                f'data-track-index="{track}" src="{src}" muted playsinline{style}></video>\n')

    bgs, js = "", []
    a = js.append

    # ── 자막(로어서드)
    caps, cap_items = "", []
    for ln in lines:
        pieces = chunk(ln["text"])
        span_ = sum(len(x) for x in pieces) or 1
        at = ln["start"]
        for j, piece in enumerate(pieces):
            d = round(ln["dur"] * len(piece) / span_, 2)
            if j == len(pieces) - 1:
                d = round(ln["start"] + ln["dur"] - at, 2)
            d = max(0.35, d)
            cid = f'{ln["i"]}_{j}'
            cap_items.append((cid, round(at, 2), d))
            caps += (f'    <div id="cap{cid}" class="clip cap" data-start="{round(at, 2)}" '
                     f'data-duration="{d}" data-track-index="30"><p>{hl(piece)}</p></div>\n')
            at += d

    # ── 1씬: 멀티뷰 월 + 투표함 카운터
    sc1 = ""
    if S(0):
        st, d = S(0)
        if wall:
            bgs += vid("wall", wall, st, d, 1, "bgw")
        sc1 = f"""
      <div id="s1" class="clip sheet" data-start="{st}" data-duration="{d}" data-track-index="2">
        <div class="box1">
          <div class="tag">개표 시작</div>
          <div class="k">{week} 신작</div>
          <div class="cnt"><b id="cnt">0</b><i>편</i></div>
          <div class="bar"><span id="cbar"></span></div>
        </div>
      </div>"""
        a(f"tl.to('#s1', {{ opacity: 1, duration: 0.1, ease: 'none' }}, {st});")
        if wall:
            a(f"tl.fromTo('#wall', {{ scale: 1.18 }}, {{ scale: 1.0, duration: {d}, ease: 'power2.out' }}, {st});")
        a(f"tl.from('#s1 .box1', {{ y: 60, opacity: 0, duration: 0.45, ease: 'expo.out' }}, {st + 0.1:.2f});")
        a(f"tl.from('#s1 .tag', {{ x: -40, opacity: 0, duration: 0.35, ease: 'back.out(2)' }}, {st + 0.3:.2f});")
        cd = max(0.9, d * 0.55)
        a("const c1 = { v: 0 }, c1E = document.getElementById('cnt');")
        a(f"tl.to(c1, {{ v: {pool}, duration: {cd:.2f}, ease: 'power2.out', "
          f"onUpdate: () => {{ c1E.textContent = Math.round(c1.v); }} }}, {st + 0.3:.2f});")
        a(f"tl.fromTo('#cbar', {{ scaleX: 0 }}, {{ scaleX: 1, duration: {cd:.2f}, ease: 'power2.out' }}, {st + 0.3:.2f});")
        a(f"tl.fromTo('#s1 .cnt', {{ scale: 1 }}, {{ scale: 1.08, duration: 0.18, ease: 'back.out(3)' }}, {st + 0.3 + cd:.2f});")
        if S(1):
            a(f"tl.set('#s1', {{ opacity: 0 }}, {S(1)[0]});")

    # ── 2씬: 투표용지 + 기표 도장 + 합계
    sc2 = ""
    if S(1):
        st, d = S(1)
        cb = [r for r in desc if r.get("cut_b")]
        if cb:
            m = max(1, min(len(cb), int(d // 1.2) + 1))
            seg = round(d / m, 3)
            for k in range(m):
                bgs += vid(f"b2_{k}", cb[k]["cut_b"], st + k * seg,
                           seg if k < m - 1 else d - k * seg, 3, "bg2")
        trs = ""
        for r in ballot:
            g = giho[r["code"]]
            face = (f'<img src="{r["face"]}" alt="">' if r.get("face")
                    else f'<span class="nf">{g}</span>')
            trs += (f'<div class="row" id="br{g}"><div class="no">{g}</div>'
                    f'<div class="fc">{face}</div>'
                    f'<div class="nm"><b>{r["code"]}</b><small>{_short_actress(r.get("actress"))}</small></div>'
                    f'<div class="sb"><span class="stamp">卜</span></div></div>')
        sc2 = f"""
      <div id="s2" class="clip sheet" data-start="{st}" data-duration="{d}" data-track-index="4">
        <div class="paper">
          <div class="ph"><b>투 표 용 지</b><small>{week} 신작 랭킹</small></div>
          <div class="rows">{trs}</div>
        </div>
        <div class="tot">
          <div class="k">투표 집계</div>
          <div class="ti up"><i>좋아요</i><b id="tL">0</b></div>
          <div class="ti dn"><i>싫어요</i><b id="tD">0</b></div>
          <div class="ti vw"><i>조회수</i><b id="tV">0</b></div>
        </div>
      </div>"""
        a(f"tl.to('#s2', {{ opacity: 1, duration: 0.1, ease: 'none' }}, {st});")
        a(f"tl.from('#s2 .paper', {{ y: 120, rotation: -4, opacity: 0, duration: 0.5, ease: 'expo.out' }}, {st + 0.05:.2f});")
        a(f"tl.from('#s2 .row', {{ x: -24, opacity: 0, duration: 0.25, ease: 'power2.out', stagger: 0.03 }}, {st + 0.25:.2f});")
        # 도장: 위에서부터 탁 탁 — 크게 시작해서 찍히며 작아진다
        stp = min(0.16, max(0.07, (d - 1.2) / max(1, n)))
        for k, r in enumerate(ballot):
            at = st + 0.55 + k * stp
            g = giho[r["code"]]
            a(f"tl.fromTo('#br{g} .stamp', {{ scale: 2.4, opacity: 0, rotation: -25 }}, "
              f"{{ scale: 1, opacity: 1, rotation: -12, duration: 0.14, ease: 'power4.in' }}, {at:.3f});")
        a(f"tl.from('#s2 .tot > *', {{ x: 40, opacity: 0, duration: 0.35, ease: 'power3.out', stagger: 0.08 }}, {st + 0.4:.2f});")
        a("const t2 = { a: 0, b: 0, c: 0 };")
        a("const tLE = document.getElementById('tL'), tDE = document.getElementById('tD'), tVE = document.getElementById('tV');")
        a(f"tl.to(t2, {{ a: {likes}, b: {dis}, c: {views}, duration: {max(0.8, d * 0.5):.2f}, ease: 'power2.out', "
          f"onUpdate: () => {{ tLE.textContent = Math.round(t2.a); tDE.textContent = Math.round(t2.b); "
          f"tVE.textContent = Math.round(t2.c).toLocaleString('en-US'); }} }}, {st + 0.55:.2f});")
        if S(2):
            a(f"tl.set('#s2', {{ opacity: 0 }}, {S(2)[0]});")

    # ── 3씬: 출구조사 — 1위 모자이크 + 도넛 게이지
    sc3 = ""
    if S(2):
        st, d = S(2)
        mos = top1.get("mos") or []
        if mos:
            seg = round(d / len(mos), 3)
            for k, src in enumerate(mos):
                # 모자이크 소재는 4.2s 뿐 — 씬이 길면 media-start 가 범위를 벗어난다(렌더 실패 실측)
                bgs += vid(f"m3_{k}", src, st + k * seg, seg if k < len(mos) - 1 else d - k * seg,
                           5, "bg3", round(k * min(seg, 4.0 / len(mos)), 3))
        R = 150
        C = round(2 * 3.14159265 * R, 1)
        sc3 = f"""
      <div id="s3" class="clip sheet" data-start="{st}" data-duration="{d}" data-track-index="6">
        <div class="exit"><b>출구조사 결과</b><small>이번 주 1위 후보</small></div>
        <div class="cand">
          <div class="qm">?</div>
          <div class="cl"><small>1위 후보</small><b>기호 ?</b></div>
        </div>
        <div class="gauge">
          <svg width="400" height="400" viewBox="0 0 400 400">
            <circle cx="200" cy="200" r="{R}" fill="none" stroke="rgba(255,255,255,.18)" stroke-width="46"/>
            <circle id="arc" cx="200" cy="200" r="{R}" fill="none" stroke="{RED}" stroke-width="46"
              stroke-dasharray="{C}" stroke-dashoffset="{C}" transform="rotate(-90 200 200)"/>
          </svg>
          <div class="pv"><b id="pct">0.0</b><i>%</i><small>득표율</small></div>
          <div class="sc">좋아요 <b>{t_l}</b> <span>:</span> 싫어요 <b>{t_d}</b></div>
          <div class="who" id="who">{who}</div>
        </div>
      </div>"""
        a(f"tl.to('#s3', {{ opacity: 1, duration: 0.1, ease: 'none' }}, {st});")
        a(f"tl.from('#s3 .exit', {{ xPercent: -105, duration: 0.42, ease: 'expo.out' }}, {st + 0.05:.2f});")
        a(f"tl.from('#s3 .cand', {{ y: 50, opacity: 0, duration: 0.4, ease: 'back.out(1.8)' }}, {st + 0.3:.2f});")
        a(f"tl.from('#s3 .gauge', {{ scale: 0.7, opacity: 0, duration: 0.45, ease: 'back.out(1.8)' }}, {st + 0.35:.2f});")
        gd = max(0.9, d * 0.45)
        off = round(C * (1 - pct / 100.0), 1)
        a(f"tl.fromTo('#arc', {{ attr: {{ 'stroke-dashoffset': {C} }} }}, "
          f"{{ attr: {{ 'stroke-dashoffset': {off} }}, duration: {gd:.2f}, ease: 'power2.out' }}, {st + 0.55:.2f});")
        a("const p3 = { v: 0 }, p3E = document.getElementById('pct');")
        a(f"tl.to(p3, {{ v: {pct}, duration: {gd:.2f}, ease: 'power2.out', "
          f"onUpdate: () => {{ p3E.textContent = p3.v.toFixed(1); }} }}, {st + 0.55:.2f});")
        a(f"tl.fromTo('#s3 .qm', {{ scale: 1.25 }}, {{ scale: 1, duration: 0.3, ease: 'back.out(2)' }}, {st + 0.55 + gd:.2f});")
        a(f"tl.from('#who', {{ y: 20, opacity: 0, duration: 0.35, ease: 'power3.out' }}, {st + 0.65 + gd:.2f});")
        if S(3):
            a(f"tl.set('#s3', {{ opacity: 0 }}, {S(3)[0]});")

    # ── 4씬: 개표 순서 — 순위 카드 플립 + 개표율 상승
    sc4, flips = "", []
    rate_js = []
    if S(3):
        st, d = S(3)
        t0 = st + 0.02
        step = max(0.18, (d - 0.5) / max(1, n))
        cards = ""
        for k, r in enumerate(desc):
            at = round(t0 + k * step, 3)
            last = k == n - 1
            dd = round((st + d - at) if last else step, 3)
            flips.append((r, at, dd, last))
            if r.get("cut_b"):
                bgs += vid(f"b4_{r['rank']}", r["cut_b"], at, dd, 7, "bg4")
            code = "? ? ?" if last else r["code"]
            sub = "개표 마감 직전" if last else f"좋아요 {int(r.get('likes') or 0)} · 싫어요 {int(r.get('dislikes') or 0)}"
            cards += (f'<div class="rc{" top" if last else ""}" id="rc{r["rank"]}">'
                      f'<div class="rk">{r["rank"]}<i>위</i></div>'
                      f'<div class="rt"><b>{code}</b><small>{sub}</small></div>'
                      f'<div class="ok">{"당선?" if last else "확정"}</div></div>')
        sc4 = f"""
      <div id="s4" class="clip sheet" data-start="{st}" data-duration="{d}" data-track-index="8">{cards}</div>"""
        a(f"tl.to('#s4', {{ opacity: 1, duration: 0.1, ease: 'none' }}, {st});")
        for k, (r, at, dd, last) in enumerate(flips):
            rid = r["rank"]
            a(f"tl.set('#rc{rid}', {{ opacity: 1 }}, {at});")
            a(f"tl.fromTo('#rc{rid}', {{ x: -80 }}, {{ x: 0, duration: {min(0.22, dd * 0.6):.3f}, ease: 'expo.out' }}, {at});")
            a(f"tl.fromTo('#rc{rid} .ok', {{ scale: 2.2, opacity: 0 }}, "
              f"{{ scale: 1, opacity: 1, duration: 0.12, ease: 'power4.in' }}, {at + min(0.14, dd * 0.4):.3f});")
            if last:
                a(f"tl.fromTo('#b4_{rid}', {{ scale: 1 }}, {{ scale: 1.08, duration: {max(0.3, dd):.2f}, ease: 'power1.out' }}, {at});")
            else:
                a(f"tl.set('#rc{rid}', {{ opacity: 0 }}, {at + dd:.3f});")
            v = 99.9 if last else round(100.0 * (k + 1) / n, 1)
            rate_js.append((at, v))
        if S(4):
            a(f"tl.set('#s4', {{ opacity: 0 }}, {S(4)[0]});")

    # ── 5씬: 당선 도장 + 화이트 플래시
    sc5 = ""
    if S(4):
        st, d = S(4)
        if top1.get("still"):
            bgs += (f'    <img id="still" class="clip cutv bg5" data-start="{st}" data-duration="{d}" '
                    f'data-track-index="9" src="{top1["still"]}" alt="">\n')
        sc5 = f"""
      <div id="s5" class="clip sheet" data-start="{st}" data-duration="{d}" data-track-index="10">
        <div class="cta"><small>마지막 순서</small><b>1위는<br><em>직접 확인하세요</em></b></div>
        <div class="seal"><span>당선</span></div>
      </div>
      <div id="flash" class="clip" data-start="{st}" data-duration="{d}" data-track-index="11"></div>"""
        a(f"tl.to('#s5', {{ opacity: 1, duration: 0.1, ease: 'none' }}, {st});")
        if top1.get("still"):
            a(f"tl.fromTo('#still', {{ scale: 1.0 }}, {{ scale: 1.12, duration: {d}, ease: 'none' }}, {st});")
        a(f"tl.from('#s5 .cta', {{ x: -60, opacity: 0, duration: 0.45, ease: 'expo.out' }}, {st + 0.1:.2f});")
        a(f"tl.fromTo('#s5 .seal', {{ scale: 3, opacity: 0, rotation: -40 }}, "
          f"{{ scale: 1, opacity: 1, rotation: -14, duration: 0.2, ease: 'power4.in' }}, {st + max(0.6, d * 0.35):.2f});")
        a(f"tl.fromTo('#s5', {{ x: 0 }}, {{ x: 10, duration: 0.05, ease: 'none', yoyo: true, repeat: 3 }}, {st + max(0.6, d * 0.35) + 0.2:.2f});")
        a(f"tl.to('#flash', {{ opacity: 1, duration: 0.2, ease: 'power2.in' }}, {st + d - 0.2:.2f});")

    # ── 지속 프레임: LIVE 버그 / 개표율 / 후보 크롤
    crawl_txt = "".join(f'<span><em>기호 {giho[r["code"]]}</em>{r["code"]}'
                        f'<small>{_short_actress(r.get("actress"))}</small></span>' for r in ballot)
    a("tl.from('#bug', { x: -50, opacity: 0, duration: 0.4, ease: 'expo.out' }, 0.05);")
    a("tl.from('#rate', { x: 50, opacity: 0, duration: 0.4, ease: 'expo.out' }, 0.1);")
    a("tl.from('#crawl', { y: 70, duration: 0.35, ease: 'expo.out' }, 0.1);")
    a(f"tl.fromTo('#crawl .run', {{ x: 0 }}, {{ x: -{int(120 * dur)}, duration: {dur}, ease: 'none' }}, 0);")
    a("tl.fromTo('#bug .dot', { opacity: 1 }, { opacity: 0.2, duration: 0.5, ease: 'none', yoyo: true, repeat: %d }, 0);"
      % max(1, int(dur / 0.5) - 1))
    a("const rt = { v: 0 }, rtE = document.getElementById('rv'), rbE = document.getElementById('rb');")
    a("const rU = () => { rtE.textContent = rt.v.toFixed(1); rbE.style.transform = 'scaleX(' + (rt.v / 100) + ')'; };")
    for at, v in rate_js:
        a(f"tl.to(rt, {{ v: {v}, duration: 0.16, ease: 'power2.out', onUpdate: rU }}, {at});")
        a(f"tl.fromTo('#rate', {{ scale: 1.06 }}, {{ scale: 1, duration: 0.18, ease: 'power2.out' }}, {at});")

    # ── 자막 와이프
    for cid, at, d in cap_items:
        a(f"tl.fromTo('#cap{cid} p', {{ clipPath: 'inset(0 100% 0 0)', opacity: 1 }}, "
          f"{{ clipPath: 'inset(0 0% 0 0)', duration: {min(0.22, d * 0.4):.2f}, ease: 'power3.out' }}, {at});")
        a(f"tl.set('#cap{cid} p', {{ opacity: 0 }}, {round(at + d, 2)});")

    audio = (f'    <audio id="nar" class="clip" data-start="0" data-duration="{dur}" '
             f'data-track-index="40" src="assets/narration.wav" data-volume="1"></audio>\n'
             if has_audio else "")
    audio += (f'    <audio id="bgm" class="clip" data-start="0" data-duration="{dur}" '
              f'data-track-index="41" src="assets/bgm.mp3" data-volume="0.55"></audio>\n'
              if has_bgm else "")
    tl = "\n".join("      " + x for x in js)

    return f"""<!doctype html>
<html lang="ko">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <style>
      @font-face {{ font-family:'Pretendard Variable'; font-weight:45 920; font-display:block;
        src:url('assets/fonts/PretendardVariable.woff2') format('woff2-variations'); }}
      @font-face {{ font-family:'Paperlogy'; font-weight:700; font-display:block;
        src:url('assets/fonts/Paperlogy-7Bold.woff2') format('woff2'); }}
      @font-face {{ font-family:'Paperlogy'; font-weight:800 900; font-display:block;
        src:url('assets/fonts/Paperlogy-8ExtraBold.woff2') format('woff2'); }}
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:1920px; height:1080px; overflow:hidden; background:{NAVY2}; }}
      body {{ font-family:{FONT}; color:{WHITE}; font-variant-numeric:tabular-nums;
        -webkit-font-smoothing:antialiased; }}
      .clip {{ position:absolute; inset:0; }}
      #bg {{ position:absolute; inset:0; z-index:0;
        background: linear-gradient(160deg, #13306f 0%, {NAVY} 45%, {NAVY2} 100%); }}
      /* 남색 격자 — 뉴스 스튜디오 월 느낌 */
      #bg::after {{ content:''; position:absolute; inset:0;
        background-image: linear-gradient(rgba(255,255,255,.05) 1px, transparent 1px),
          linear-gradient(90deg, rgba(255,255,255,.05) 1px, transparent 1px);
        background-size: 80px 80px; }}

      .cutv {{ width:1920px; height:1080px; object-fit:cover; transform-origin:center center; }}
      .bgw {{ z-index:1; filter:brightness(.62) saturate(1.05); }}
      .bg2 {{ z-index:2; filter:brightness(.32) saturate(.7) blur(2px); }}
      .bg3 {{ z-index:3; filter:brightness(.55) saturate(1.1); }}
      .bg4 {{ z-index:4; filter:brightness(.6) saturate(1.05); }}
      .bg5 {{ z-index:5; filter:brightness(.55) blur(14px); }}
      .sheet {{ opacity:0; z-index:20; }}

      /* ── 지속 프레임 */
      #bug {{ position:absolute; left:56px; top:44px; right:auto; bottom:auto; width:max-content;
        height:max-content; display:flex; z-index:70; box-shadow:0 8px 28px rgba(0,0,0,.45); }}
      #bug .live {{ background:{RED}; color:{WHITE}; font-weight:900; font-size:30px;
        letter-spacing:.08em; padding:10px 20px; display:flex; align-items:center; gap:12px; }}
      #bug .dot {{ width:14px; height:14px; border-radius:50%; background:{WHITE}; }}
      #bug .tt {{ background:{WHITE}; color:{INK}; font-weight:800; font-size:30px;
        padding:10px 24px; letter-spacing:.02em; }}
      #rate {{ position:absolute; right:56px; top:44px; left:auto; bottom:auto; width:330px;
        height:max-content; z-index:70; background:{NAVY}; border-top:6px solid {RED};
        padding:12px 22px 16px; box-shadow:0 8px 28px rgba(0,0,0,.45); transform-origin:right top; }}
      #rate .l {{ margin-bottom:8px; font-size:24px; font-weight:700; color:{GRAY}; letter-spacing:.12em; }}
      #rate .v {{ font-family:{DISP}; font-size:62px; font-weight:900; line-height:1.15; color:{WHITE}; }}
      #rate .v i {{ font-style:normal; font-size:32px; margin-left:4px; color:{REDT}; }}
      #rate .rbar {{ margin-top:10px; height:8px; background:rgba(255,255,255,.18); }}
      #rate .rbar span {{ display:block; height:100%; background:{RED}; transform-origin:left center;
        transform:scaleX(0); }}
      #crawl {{ position:absolute; left:0; right:0; bottom:0; top:auto; height:62px; z-index:70;
        background:{NAVY2}; display:flex; align-items:center; overflow:hidden;
        border-top:3px solid {RED}; }}
      #crawl .hd {{ position:relative; z-index:2; height:100%; display:flex; align-items:center;
        padding:0 26px; background:{RED}; font-weight:900; font-size:28px; letter-spacing:.06em;
        flex:0 0 auto; }}
      #crawl .vp {{ flex:1; overflow:hidden; height:100%; }}
      #crawl .run {{ display:flex; white-space:nowrap; height:100%; align-items:center; }}
      #crawl .run span {{ font-size:28px; font-weight:700; padding:0 34px; color:{WHITE};
        border-right:2px solid rgba(255,255,255,.2); }}
      #crawl .run em {{ font-style:normal; color:{REDT}; margin-right:12px; font-weight:900; }}
      #crawl .run small {{ font-size:24px; color:{GRAY}; margin-left:12px; font-weight:600; }}

      /* ── 1씬 */
      #s1 {{ display:flex; align-items:center; justify-content:center; }}
      .box1 {{ position:relative; background:rgba(6,18,47,.92); padding:46px 90px 50px;
        border-top:10px solid {RED}; text-align:center; min-width:880px;
        box-shadow:0 30px 90px rgba(0,0,0,.6); }}
      .box1 .tag {{ position:absolute; left:-18px; top:-48px; background:{RED}; color:{WHITE};
        font-weight:900; font-size:34px; padding:8px 22px; letter-spacing:.08em; }}
      .box1 .k {{ font-size:40px; font-weight:700; color:{GRAY}; letter-spacing:.1em; }}
      .box1 .cnt {{ font-family:{DISP}; font-weight:900; line-height:1; margin-top:6px;
        transform-origin:center center; }}
      .box1 .cnt b {{ font-size:260px; letter-spacing:-.04em; color:{WHITE}; }}
      .box1 .cnt i {{ font-style:normal; font-size:96px; color:{REDT}; margin-left:10px; }}
      .box1 .bar {{ margin-top:18px; height:12px; background:rgba(255,255,255,.15); }}
      .box1 .bar span {{ display:block; height:100%; background:{RED}; transform-origin:left center; }}

      /* ── 2씬: 투표용지 */
      #s2 {{ display:flex; align-items:center; gap:70px; padding:130px 120px 190px 140px; }}
      .paper {{ width:820px; background:{PAPER}; color:{INK}; padding:22px 30px 26px;
        box-shadow:0 30px 80px rgba(0,0,0,.6); }}
      .paper .ph {{ display:flex; align-items:baseline; justify-content:space-between;
        border-bottom:4px double {INK}; padding-bottom:10px; margin-bottom:8px; }}
      .paper .ph b {{ font-size:46px; font-weight:900; letter-spacing:.3em; }}
      .paper .ph small {{ font-size:24px; font-weight:700; color:#5a6585; }}
      .paper .row {{ display:flex; align-items:center; height:62px; border-bottom:2px solid #c9c3b3; }}
      .paper .no {{ width:62px; height:50px; display:flex; align-items:center; justify-content:center;
        background:{INK}; color:{WHITE}; font-family:{DISP}; font-size:32px; font-weight:800; }}
      .paper .fc {{ width:50px; height:50px; margin:0 16px; border-radius:50%; overflow:hidden;
        background:#d9d3c2; display:flex; align-items:center; justify-content:center; }}
      .paper .fc img {{ width:100%; height:100%; object-fit:cover; }}
      .paper .fc .nf {{ font-weight:800; color:#5a6585; }}
      .paper .nm {{ flex:1; display:flex; align-items:baseline; gap:14px; min-width:0; }}
      .paper .nm b {{ font-size:32px; font-weight:800; letter-spacing:.01em; }}
      .paper .nm small {{ font-size:24px; font-weight:600; color:#5a6585; white-space:nowrap;
        overflow:hidden; text-overflow:ellipsis; }}
      .paper .sb {{ width:96px; height:52px; border-left:2px solid #c9c3b3;
        display:flex; align-items:center; justify-content:center; }}
      .stamp {{ width:46px; height:46px; border-radius:50%; border:5px solid {RED}; color:{RED};
        font-size:24px; font-weight:900; display:flex; align-items:center; justify-content:center;
        opacity:0; }}
      .tot {{ flex:1; display:flex; flex-direction:column; gap:18px; }}
      .tot .k {{ font-size:36px; font-weight:800; letter-spacing:.14em; color:{WHITE};
        border-left:10px solid {RED}; padding-left:20px; }}
      .tot .ti {{ background:rgba(6,18,47,.9); padding:18px 28px; display:flex;
        align-items:baseline; justify-content:space-between; border-left:10px solid {GRAY}; }}
      .tot .ti.up {{ border-left-color:{RED}; }}
      .tot .ti i {{ font-style:normal; font-size:34px; font-weight:700; color:{GRAY}; }}
      .tot .ti b {{ font-family:{DISP}; font-size:84px; font-weight:900; line-height:1; color:{WHITE}; }}

      /* ── 3씬: 출구조사 */
      #s3 .exit {{ position:absolute; left:0; top:150px; padding:18px 70px 18px 140px;
        background:{RED}; display:flex; align-items:baseline; gap:26px;
        box-shadow:0 18px 50px rgba(0,0,0,.5); }}
      #s3 .exit b {{ font-family:{DISP}; font-size:84px; font-weight:900; letter-spacing:-.01em; }}
      #s3 .exit small {{ font-size:34px; font-weight:700; }}
      #s3 .cand {{ position:absolute; left:140px; top:360px; width:520px; height:460px;
        background:rgba(6,18,47,.9); border-top:10px solid {WHITE};
        display:flex; flex-direction:column; align-items:center; justify-content:center; }}
      #s3 .qm {{ font-family:{DISP}; font-size:280px; font-weight:900; line-height:1; color:{WHITE}; }}
      #s3 .cl {{ text-align:center; }}
      #s3 .cl small {{ display:block; font-size:30px; color:{GRAY}; font-weight:700; letter-spacing:.1em; }}
      #s3 .cl b {{ font-size:54px; font-weight:900; }}
      #s3 .gauge {{ position:absolute; right:150px; top:300px; width:640px; height:600px;
        display:flex; flex-direction:column; align-items:center; }}
      #s3 .gauge svg {{ display:block; }}
      #s3 .pv {{ position:absolute; top:130px; left:0; right:0; text-align:center; }}
      #s3 .pv b {{ font-family:{DISP}; font-size:118px; font-weight:900; line-height:1; }}
      #s3 .pv i {{ font-style:normal; font-size:52px; font-weight:900; color:{REDT}; }}
      #s3 .pv small {{ display:block; font-size:30px; font-weight:700; color:{GRAY}; letter-spacing:.2em; }}
      #s3 .sc {{ margin-top:10px; font-size:44px; font-weight:800; background:rgba(6,18,47,.9);
        padding:8px 26px; }}
      #s3 .sc b {{ font-family:{DISP}; font-size:56px; color:{WHITE}; }}
      #s3 .sc span {{ color:{REDT}; margin:0 8px; }}
      #s3 .who {{ margin-top:12px; font-size:36px; font-weight:800; color:{WHITE};
        text-shadow:0 3px 14px rgba(0,0,0,.95); }}
      #s3 .who u {{ text-decoration:none; color:{REDT}; }}

      /* ── 4씬: 개표 카드 */
      .rc {{ position:absolute; left:140px; top:auto; bottom:240px; width:1080px; height:220px;
        display:flex; align-items:stretch; opacity:0; box-shadow:0 24px 70px rgba(0,0,0,.55); }}
      .rc .rk {{ width:300px; background:{RED}; font-family:{DISP}; font-size:150px; font-weight:900;
        line-height:220px; text-align:center; letter-spacing:-.04em; }}
      .rc .rk i {{ font-style:normal; font-size:60px; margin-left:4px; }}
      .rc .rt {{ flex:1; background:{WHITE}; color:{INK}; padding:0 40px; display:flex;
        flex-direction:column; justify-content:center; }}
      .rc .rt b {{ font-family:{DISP}; font-size:92px; font-weight:900; letter-spacing:-.01em; line-height:1.05; }}
      .rc .rt small {{ font-size:34px; font-weight:700; color:#5a6585; }}
      .rc .ok {{ position:absolute; right:-40px; top:-40px; width:150px; height:150px; border-radius:50%;
        border:8px solid {RED}; background:rgba(255,255,255,.92); color:{RED}; font-size:44px; font-weight:900;
        display:flex; align-items:center; justify-content:center; transform:rotate(-12deg); }}
      .rc.top .rk {{ background:{NAVY}; border:6px solid {RED}; }}

      /* ── 5씬 */
      #s5 .cta {{ position:absolute; left:140px; top:300px; }}
      #s5 .cta small {{ display:inline-block; background:{RED}; font-size:40px; font-weight:900;
        padding:8px 22px; letter-spacing:.06em; }}
      #s5 .cta b {{ display:block; margin-top:20px; font-family:{DISP}; font-size:150px; font-weight:900;
        line-height:1.02; letter-spacing:-.03em; text-shadow:0 10px 40px rgba(0,0,0,.8); }}
      #s5 .cta em {{ font-style:normal; color:{WHITE}; }}
      #s5 .seal {{ position:absolute; right:230px; top:290px; width:400px; height:400px; border-radius:50%;
        border:22px solid {RED}; display:flex; align-items:center; justify-content:center;
        background:rgba(255,255,255,.93); box-shadow:0 0 0 8px rgba(229,35,44,.35), 0 20px 60px rgba(0,0,0,.5); }}
      #s5 .seal span {{ font-family:{DISP}; font-size:150px; font-weight:900; color:{RED};
        letter-spacing:-.02em; }}
      #flash {{ background:#fff; opacity:0; z-index:60; }}

      /* ── 자막: 흰 로어서드 */
      .cap {{ z-index:80; display:flex; align-items:flex-end; padding:0 0 92px 56px; }}
      .cap p {{ position:relative; background:{WHITE}; color:{INK}; font-size:60px; font-weight:800;
        line-height:1.2; letter-spacing:-.02em; padding:14px 34px 14px 46px; max-width:1500px;
        box-shadow:0 12px 36px rgba(0,0,0,.45); }}
      .cap p::before {{ content:''; position:absolute; left:0; top:0; bottom:0; width:16px; background:{RED}; }}
      .cap .n, .cap .hi {{ color:{RED}; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur}"
         data-width="1920" data-height="1080">
      <div id="bg"></div>
{bgs}{sc1}{sc2}{sc3}{sc4}{sc5}

      <div id="bug" class="clip" data-start="0" data-duration="{dur}" data-track-index="20">
        <div class="live"><span class="dot"></span>LIVE</div>
        <div class="tt">{week} 신작 개표방송</div>
      </div>
      <div id="rate" class="clip" data-start="0" data-duration="{dur}" data-track-index="21">
        <div class="l">개표율</div>
        <div class="v"><span id="rv">0.0</span><i>%</i></div>
        <div class="rbar"><span id="rb"></span></div>
      </div>
      <div id="crawl" class="clip" data-start="0" data-duration="{dur}" data-track-index="22">
        <div class="hd" data-layout-allow-overlap>후보 {n}</div>
        <div class="vp"><div class="run" data-layout-allow-overflow data-layout-allow-overlap>{crawl_txt}{crawl_txt}{crawl_txt}</div></div>
      </div>

{caps}{audio}    </div>

    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
{tl}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
