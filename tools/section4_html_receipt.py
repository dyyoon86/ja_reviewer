# -*- coding: utf-8 -*-
r"""섹션4 인트로·아웃트로 — 스타일 "receipt"(영수증). 컨셉 목록 4번(section4/인트로_컨셉.md).

  section4_intro.py build --style receipt  → build_intro()
  section4_outro.py build --style receipt  → build_outro()

아래쪽 프린터에서 종이가 **위로** 밀려 올라온다(실제 영수증과 같은 방향) — 머리글이 먼저 나오고
새 줄은 늘 프린터 입구에서 찍힌다. 인트로에서 뽑기 시작한 영수증을 아웃트로에서 뜯어 앞뒤를 잇는다.

  색  진초록 카운터 + 흰 종이 + 검정 잉크 + 노란 형광펜 + 빨간 도장
  인트로 4줄  ① 1위는 좋아요도 싫어요도 1등  ② 싫어요 0개 N편(형광펜)  ③ 왜 1위가 아닐까(?)
              ④ 꼴찌→2위 주르륵, 1위에서 용지 걸림 → 흰 플래시 → 본편
  아웃트로 4줄 ① 1위까지 찍고 뜯는다  ② 좋아요였나 싫어요였나 + 댓글창
              ③ 좋아요·하이프·구독 도장  ④ 지난주 자리(엔드스크린 800x450)

★1위 품번·배우는 인트로 HTML 에 아예 넣지 않는다(번진 자리표시만) — 본편 스포 방지.
★숫자는 수집 사이트 기록이다. '여러분이 눌렀다'고 말하지 않는다.
★2026-12-14 "이펙트가 너무 없다" → 인트로는 본편 컷을 화면에 깔고 컷 전환·흔들림·번쩍임·종이 파편을 넣었다.
  컷은 prep_clips 가 {품번}_final.mp4 에서 뽑는다(_인트로/컷.json 으로 시작점 지정). 블러판은 회색 카드.
  인포카드는 필요 없다. 아웃트로는 본편 뒤라 1위 얼굴을 그대로 쓴다(reveal=True).
효과음은 외부 파일 없이 합성한다(make_sfx). 난수는 고정 시드.
"""
import math
import re
import wave

from section4_html import chunk, hl

BG, BG2 = "#0f5b4a", "#0a4034"
PAPER, INK, FADE = "#fbfbf7", "#16181a", "#5c6164"
MARK, RED = "#ffe14a", "#d3222b"
FONT = '"Pretendard Variable", sans-serif'
DISP = '"Paperlogy", "Pretendard Variable", sans-serif'
SLOT_Y = 905                       # 프린터 입구 y — 종이는 이 선 위로만 보인다
PX, PW = 1010, 800                 # 종이 왼쪽·폭
SLOT = dict(left=1000, top=250, w=800, h=450)      # 유튜브 엔드스크린 자리


def _act(a):
    return (a or "").split(",")[0].strip()


def facts(rows):
    """대본이 기대는 기록 — 1위가 좋아요·싫어요 모두 단독 최다인지, 싫어요 0개가 몇 편인지."""
    rows = sorted(rows, key=lambda r: r["rank"])
    L = [int(r.get("likes") or 0) for r in rows]
    D = [int(r.get("dislikes") or 0) for r in rows]
    both = bool(rows) and all(x[0] == max(x) and x.count(x[0]) == 1 for x in (L, D))
    return {"top_both": both, "zeros": [r for r, d in zip(rows, D) if d == 0], "n": len(rows)}


# ────────────────────────────────────────────────────────── 효과음

def make_sfx(dst, events, dur, sr=44100):
    """events = [(종류, 시작초, 길이)] → wav 한 장. 종류: print / stamp / tear / jam"""
    import numpy as np
    rng = np.random.default_rng(42)
    buf = np.zeros(int(sr * dur) + sr, dtype=np.float64)

    def add(t, x):
        i = max(0, int(t * sr))
        x = x[:max(0, len(buf) - i)]
        buf[i:i + len(x)] += x

    for kind, t, d in events:
        m = max(1, int(sr * d))
        tt = np.arange(m) / sr
        env = np.clip(np.minimum(tt / 0.01, (d - tt) / 0.03), 0, 1)
        noise = np.diff(rng.standard_normal(m + 1))
        if kind == "print":            # 감열 프린터: 잘게 끊기는 고음 잡음 + 모터음
            gate = (np.sin(2 * np.pi * 38 * tt) > -0.1) * 1.0
            add(t, env * (0.075 * noise * gate + 0.035 * np.sign(np.sin(2 * np.pi * 190 * tt))))
        elif kind == "stamp":          # 쿵
            add(t, 0.75 * np.sin(2 * np.pi * (95 - 30 * tt / d) * tt) * np.exp(-tt * 18) * env
                + 0.12 * noise * np.exp(-tt * 70))
        elif kind == "tear":           # 찌익
            add(t, 0.2 * noise * env * (0.4 + 0.6 * tt / d) * (0.6 + 0.4 * rng.random(m)))
        elif kind == "boom":           # 저음 폭발
            add(t, 0.85 * np.sin(2 * np.pi * (62 - 22 * tt / d) * tt) * np.exp(-tt * 5) * env
                + 0.16 * noise * np.exp(-tt * 16))
        elif kind == "whoosh":         # 휙
            add(t, 0.11 * noise * np.sin(np.pi * tt / d) ** 2)
        elif kind == "click":          # 셔터
            add(t, 0.2 * noise * np.exp(-tt * 90))
        elif kind == "beep":           # 바코드 스캐너
            add(t, 0.09 * env * np.sin(2 * np.pi * 2100 * tt))
        elif kind == "jam":            # 삑 삑
            add(t, 0.11 * env * np.sign(np.sin(2 * np.pi * 880 * tt))
                * (np.sin(2 * np.pi * 5 * tt) > 0))
    pcm = (np.clip(buf[:int(sr * dur)], -0.95, 0.95) * 32767).astype("<i2")
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ────────────────────────────────────────────────────────── 공통

def _windows(lines, dur):
    s = [0.0 if i == 0 else max(0.0, ln["start"] - 0.2) for i, ln in enumerate(lines)]
    return [(round(a, 2), round((s[i + 1] if i + 1 < len(s) else dur) - a, 2))
            for i, a in enumerate(s)]


def _pieces(ln):
    """자막 조각 → [(글, 시작, 길이)]. 말 길이를 글자 수로 나눈다."""
    ps = chunk(ln["text"])
    tot = sum(len(x) for x in ps) or 1
    at, out = ln["start"], []
    for j, p in enumerate(ps):
        d = (ln["start"] + ln["dur"] - at if j == len(ps) - 1 else ln["dur"] * len(p) / tot)
        out.append((p, round(at, 2), round(max(0.35, d), 2)))
        at += d
    return out


def _caps(lines):
    h, js = "", []
    for ln in lines:
        ps = _pieces(ln)
        for j, (p, at, d) in enumerate(ps):
            end = ps[j + 1][1] if j + 1 < len(ps) else round(at + d + 0.14, 2)
            h += (f'    <div id="cap{ln["i"]}_{j}" class="clip cap" data-start="{at}" '
                  f'data-duration="{end - at:.2f}" data-track-index="30"><p>{hl(p)}</p></div>\n')
            js.append(f"tl.from('#cap{ln['i']}_{j} p', {{ y: 26, opacity: 0, duration: 0.16, "
                      f"ease: 'power3.out' }}, {at});")
    return h, js


CSS = f"""
      @font-face {{ font-family:'Pretendard Variable'; font-weight:45 920; font-display:block;
        src:url('assets/fonts/PretendardVariable.woff2') format('woff2-variations'); }}
      @font-face {{ font-family:'Paperlogy'; font-weight:700; font-display:block;
        src:url('assets/fonts/Paperlogy-7Bold.woff2') format('woff2'); }}
      @font-face {{ font-family:'Paperlogy'; font-weight:800 900; font-display:block;
        src:url('assets/fonts/Paperlogy-8ExtraBold.woff2') format('woff2'); }}
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:1920px; height:1080px; overflow:hidden; background:{BG2}; }}
      body {{ font-family:{FONT}; color:#fff; font-variant-numeric:tabular-nums; word-break:keep-all;
        -webkit-font-smoothing:antialiased; }}
      .clip {{ position:absolute; inset:0; }}
      #bg {{ position:absolute; inset:0;
        background:linear-gradient(180deg, {BG} 0%, {BG} 70%, {BG2} 100%); }}
      .head {{ z-index:20; inset:54px auto auto 90px; width:max-content; height:max-content;
        font-size:32px; font-weight:700; }}

      /* 프린터 + 종이 */
      .feed {{ inset:0 auto auto {PX - 60}px; width:{PW + 120}px; height:{SLOT_Y}px;
        overflow:hidden; z-index:10; }}
      .paper {{ position:absolute; left:60px; top:0; width:{PW}px; background:{PAPER}; color:{INK};
        box-shadow:0 0 50px rgba(0,0,0,.35); }}
      .printer {{ z-index:12; inset:{SLOT_Y - 12}px auto auto {PX - 90}px; width:{PW + 180}px;
        height:300px; background:#24282b; border-radius:26px 26px 0 0;
        box-shadow:0 -10px 40px rgba(0,0,0,.35); }}
      .printer .mouth {{ position:absolute; left:60px; right:60px; top:8px; height:16px;
        background:#0b0d0e; border-radius:8px; }}
      .printer .led {{ position:absolute; right:74px; top:62px; width:26px; height:26px;
        border-radius:50%; background:#4be08a; }}
      .printer .msg {{ position:absolute; left:74px; top:50px; font-size:38px; font-weight:800;
        color:#e9ecec; }}
      .row {{ position:absolute; left:56px; right:56px; display:flex; align-items:center;
        white-space:nowrap; }}
      .row .r {{ margin-left:auto; display:flex; gap:26px; align-items:center; }}
      .dash {{ position:absolute; left:56px; right:56px; border-top:5px dashed {INK}; }}
      .h1 {{ font-family:{DISP}; font-weight:900; font-size:74px; letter-spacing:-.03em; }}
      .h2 {{ font-size:40px; font-weight:800; }}
      .sm {{ font-weight:600; color:{FADE}; }}
      .it {{ font-size:40px; font-weight:800; }}
      .it small {{ font-size:30px; font-weight:600; color:{FADE}; margin-left:16px; }}
      .it .rk {{ width:104px; }}
      .num {{ font-family:{DISP}; font-weight:900; font-size:88px; letter-spacing:-.03em; }}
      .smudge {{ filter:blur(9px); font-weight:900; letter-spacing:.04em; }}
      .row > *:not(.hl) {{ position:relative; z-index:1; }}
      .row .hl {{ position:absolute; left:-14px; right:-14px; top:8px; bottom:8px;
        background:{MARK}; transform-origin:left center; z-index:0; }}
      .qm {{ font-family:{DISP}; font-weight:900; color:{RED}; font-size:62px; }}

      /* 왼쪽 큰 글 */
      .say {{ z-index:20; inset:190px auto auto 90px; width:860px; height:580px; }}
      .say .k {{ font-size:52px; font-weight:800; }}
      .say .big {{ font-family:{DISP}; font-weight:900; font-size:230px; line-height:1.05;
        letter-spacing:-.05em; white-space:nowrap; }}
      .say .mid {{ font-family:{DISP}; font-weight:900; font-size:118px; line-height:1.15;
        letter-spacing:-.04em; }}
      .say em {{ font-style:normal; color:{MARK}; }}
      .pair {{ display:flex; gap:90px; margin-top:40px; }}
      .stamp {{ display:inline-flex; align-items:center; justify-content:center;
        border:12px solid {RED}; color:{RED}; font-family:{DISP}; font-weight:900;
        letter-spacing:-.02em; background:{PAPER}; }}

      .cap {{ z-index:80; inset:auto auto 84px 90px; width:820px; height:max-content; }}
      .cap p {{ display:inline-block; font-size:56px; font-weight:800; line-height:1.25;
        letter-spacing:-.02em; background:{INK}; color:#fff; padding:14px 30px; }}
      .cap .n, .cap .hi {{ color:{MARK}; }}
      #flash {{ background:#fff; opacity:0; z-index:90; }}
"""

CSS_OUT = f"""
      .it.lst {{ font-size:34px; }}
      .it.lst .r, .it.top .r {{ font-size:32px; }}
      .sum {{ font-size:64px; }}
      .sc {{ z-index:15; }}
      .vs {{ position:absolute; left:90px; top:170px; display:flex; gap:70px; }}
      .card {{ width:500px; height:520px; background:{PAPER}; color:{INK}; display:flex;
        flex-direction:column; align-items:center; justify-content:center;
        box-shadow:0 20px 50px rgba(0,0,0,.3); }}
      .card b {{ font-family:{DISP}; font-size:270px; line-height:1; letter-spacing:-.05em; }}
      .card span {{ font-size:64px; font-weight:800; margin-top:14px; }}
      .card.no b {{ color:{RED}; }}
      .cmt {{ position:absolute; left:1230px; top:330px; width:610px; height:200px; background:#fff;
        color:{INK}; border-radius:24px; display:flex; align-items:center; padding:0 36px; gap:20px;
        font-size:40px; font-weight:700; white-space:nowrap; }}
      .cmt i {{ width:70px; height:70px; border-radius:50%; background:{BG}; flex:0 0 auto; }}
      .cmt u {{ width:5px; height:52px; background:{INK}; margin-left:-12px; }}
      .sheet3 {{ position:absolute; left:360px; top:120px; width:1200px; height:660px;
        background:{PAPER}; color:{INK}; padding:56px 70px; box-shadow:0 20px 60px rgba(0,0,0,.35); }}
      .sheet3 .sm {{ margin-top:10px; font-size:38px; }}
      .sts {{ display:flex; gap:44px; margin-top:80px; }}
      .sts .stamp {{ width:324px; height:260px; font-size:92px; border-radius:30px; }}
      .sts .sub {{ background:{RED}; color:#fff; }}
      .last {{ position:absolute; left:90px; top:270px; width:820px; }}
      .last .k {{ font-size:56px; font-weight:800; }}
      .last .big {{ font-family:{DISP}; font-weight:900; font-size:200px; letter-spacing:-.05em;
        line-height:1.1; white-space:nowrap; }}
      .last em {{ font-style:normal; color:{MARK}; }}
      .last svg {{ margin-top:26px; overflow:visible; }}
      .slot {{ position:absolute; left:{SLOT['left']}px; top:{SLOT['top']}px; width:{SLOT['w']}px;
        height:{SLOT['h']}px; background:{PAPER}; outline:6px dashed {MARK}; outline-offset:14px;
        display:flex; align-items:center; justify-content:center; }}
"""


def _page(body, js, dur, has_audio, has_bgm, has_sfx, extra=""):
    au = ""
    for ok, i, f, v in ((has_audio, 40, "narration.wav", 1), (has_bgm, 41, "bgm.mp3", 0.5),
                        (has_sfx, 42, "sfx.wav", 0.4)):
        if ok:
            au += (f'    <audio id="au{i}" class="clip" data-start="0" data-duration="{dur}" '
                   f'data-track-index="{i}" src="assets/{f}" data-volume="{v}"></audio>\n')
    tl = "\n".join("      " + x for x in js)
    return f"""<!doctype html>
<html lang="ko">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <style>{CSS}{extra}    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1920" data-height="1080">
      <div id="bg"></div>
{body}
{au}    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
{tl}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""


class Paper:
    """좌표를 계산으로만 잡는 종이 — feed(t, d, 높이)가 그 높이까지 위로 밀어 올린다."""

    def __init__(self, pid="paper"):
        self.pid, self.h, self.html, self.out = pid, 0, "", 0
        self.js, self.sfx = [f"tl.set('#{pid}', {{ y: {SLOT_Y} }}, 0);"], []

    def row(self, inner, h, cls="it"):
        self.html += f'<div class="row {cls}" style="top:{self.h}px;height:{h}px">{inner}</div>'
        self.h += h

    def dash(self, gap=34):
        self.html += f'<div class="dash" style="top:{self.h + gap // 2}px"></div>'
        self.h += gap

    def pad(self, h):
        self.h += h

    def feed(self, t, d, upto, steps=None):
        n = steps or max(3, int(d / 0.07))
        self.js.append(
            f"tl.fromTo('#{self.pid}', {{ y: {SLOT_Y - self.out} }}, {{ y: {SLOT_Y - upto}, "
            f"duration: {d:.2f}, ease: 'steps({n})', immediateRender: false }}, {t:.2f});")
        self.sfx.append(("print", t, d))
        self.out = upto

    def render(self, dur):
        return (f'      <div id="feed" class="clip feed" data-start="0" data-duration="{dur}" '
                f'data-track-index="10"><div class="paper" id="{self.pid}" '
                f'style="height:{self.h}px" '
                f'data-layout-allow-overflow>{self.html}</div></div>\n')


def _header(p, week, pool):
    p.pad(34)
    p.row("딸딸기 영수증", 92, "h1")
    p.row(f'<span>{week} 신작</span><span class="r">{f"{pool}편 수집" if pool else ""}</span>', 56, "h2")
    p.dash()


def _printer(dur, msg):
    return (f'      <div id="printer" class="clip printer" data-start="0" data-duration="{dur}" '
            f'data-track-index="12"><div class="mouth"></div><div class="msg" id="pmsg">{msg}</div>'
            f'<div class="led" id="led"></div></div>\n')


def _say(i, win, inner):
    return (f'      <div id="say{i}" class="clip say" data-start="{win[0]}" data-duration="{win[1]}" '
            f'data-track-index="{19 + i}">{inner}</div>\n')


def _head(week, dur):
    return (f'      <div id="head" class="clip head" data-start="0" data-duration="{dur}" '
            f'data-track-index="18">{week} 신작 랭킹</div>\n')


def _ld(r):
    return (f'<span class="r"><span>좋아요 {int(r["likes"] or 0)}</span>'
            f'<span>싫어요 {int(r["dislikes"] or 0)}</span></span>')


def _slam(sel, t, frm=2.6, rot=0, d=0.15):
    return (f"tl.fromTo('{sel}', {{ scale: {frm}, opacity: 0, rotation: {rot * 3} }}, "
            f"{{ scale: 1, opacity: 1, rotation: {rot}, duration: {d}, ease: 'power4.in' }}, {t:.2f});")


# ────────────────────────────────────────────────────────── 인트로

class Fx:
    """영상 깔기·흔들림·번쩍임·파동·스캔선·종이 파편 — 인트로와 아웃트로가 같이 쓴다."""

    def __init__(self, js, ev):
        self.js, self.ev, self.over, self.n = js, ev, "", 0

    def video(self, src, t, d, track):
        self.n += 1
        return (f'<video id="v{self.n}" class="clip" data-start="{t:.3f}" data-duration="{d:.3f}" '
                f'data-media-start="0" data-track-index="{track}" src="{src}" muted playsinline></video>')

    def shake(self, t, amp=16, k=7):
        for i in range(k):
            a = amp * (1 - i / k) * (1 if i % 2 else -1)
            self.js.append(f"tl.set('.shk', {{ x: {a:.1f}, y: {-a * .6:.1f} }}, {t + i * .034:.3f});")
        self.js.append(f"tl.set('.shk', {{ x: 0, y: 0 }}, {t + k * .034:.3f});")

    def flash(self, sel, t, o=.8, d=.22):
        self.js.append(f"tl.set('{sel}', {{ opacity: {o} }}, {t:.3f});")
        self.js.append(f"tl.to('{sel}', {{ opacity: 0, duration: {d}, ease: 'power2.out' }}, {t + .034:.3f});")
        self.js.append(f"tl.set('{sel}', {{ opacity: 0 }}, {t + .04 + d:.3f});")

    def ring(self, x, y, t):
        self.n += 1
        self.over += f'<div class="ring" id="r{self.n}" style="left:{x - 210}px;top:{y - 210}px"></div>'
        self.js.append(f"tl.fromTo('#r{self.n}', {{ scale: .3, opacity: .95 }}, {{ scale: 2.7, opacity: 0, "
                  f"duration: .45, ease: 'power2.out', immediateRender: false }}, {t:.2f});")

    def scan(self, t):
        self.js.append(f"tl.set('#scan', {{ y: 0, opacity: 1 }}, {t:.2f});")
        self.js.append(f"tl.to('#scan', {{ y: 1200, duration: .3, ease: 'power1.in' }}, {t:.2f});")
        self.js.append(f"tl.set('#scan', {{ opacity: 0 }}, {t + .31:.2f});")
        self.ev.append(("beep", t, .11))

    def burst(self, t, count, reach):
        for k in range(count):              # 난수 없이 황금각으로 흩는다
            self.n += 1
            a = math.radians(198 + (k * 137.5) % 144)
            r = reach * (.45 + .55 * ((k * 61) % 100) / 100)
            x, y = r * math.cos(a) * 1.25, r * math.sin(a)
            col = (PAPER, MARK, PAPER, RED)[k % 4]
            self.over += (f'<i class="bit" id="p{self.n}" style="width:{18 + k * 7 % 30}px;'
                     f'height:{12 + k * 5 % 22}px;background:{col}"></i>')
            self.js.append(f"tl.fromTo('#p{self.n}', {{ x: 0, y: 0, rotation: 0, opacity: 1 }}, {{ x: {x:.0f}, y: {y:.0f}, "
                      f"rotation: {(k * 97) % 720 - 360}, duration: .5, ease: 'power3.out', immediateRender: false }}, {t:.2f});")
            self.js.append(f"tl.to('#p{self.n}', {{ y: {y + 900:.0f}, opacity: 0, duration: .8, ease: 'power2.in' }}, {t + .5:.2f});")


CSS_IN = f"""
      #cam, .shk {{ position:absolute; inset:0; transform-origin:73% 60%; }}
      .full, .pane {{ position:absolute; left:0; top:0; height:1080px; overflow:hidden; }}
      .full {{ width:1920px; }}
      .pane {{ width:1130px; }}
      .full video, .pane video {{ position:absolute; left:0; top:0; width:100%; height:100%; object-fit:cover; }}
      .gray {{ position:absolute; inset:0; background:#8b9094; }}
      .gray p {{ position:absolute; left:230px; top:210px; font-size:72px; font-weight:800; color:{INK}; }}
      .shade {{ position:absolute; inset:0;
        background:linear-gradient(90deg, rgba(5,30,24,.78) 0%, rgba(5,30,24,.42) 60%, rgba(5,30,24,.66) 100%); }}
      .shade.lo {{ background:linear-gradient(0deg, rgba(5,30,24,.92) 0%, rgba(5,30,24,.5) 45%, rgba(5,30,24,.05) 80%); }}
      .say, .cd {{ text-shadow:0 6px 30px rgba(0,0,0,.55); }}
      .say {{ width:880px; height:640px; }}
      .head {{ text-shadow:0 2px 10px rgba(0,0,0,.6); }}
      #txt {{ z-index:25; }}
      .hot {{ position:absolute; inset:0; background:{RED}; opacity:0; z-index:40; }}
      .wht {{ position:absolute; inset:0; background:#fff; opacity:0; z-index:41; }}
      #scan {{ position:absolute; left:0; top:-60px; width:1920px; height:14px; background:#ff3b44; opacity:0;
        box-shadow:0 0 50px 22px rgba(255,59,68,.6); z-index:45; }}
      .ring {{ position:absolute; width:420px; height:420px; border:16px solid {MARK}; border-radius:50%; opacity:0; z-index:19; }}
      .bit {{ position:absolute; left:1410px; top:880px; background:{PAPER}; opacity:0; z-index:46; }}
      .pics {{ z-index:21; }}
      .pic {{ position:absolute; width:392px; height:262px; background:{PAPER}; color:{INK}; padding:12px 12px 0;
        box-shadow:0 16px 40px rgba(0,0,0,.5); }}
      .pic .im {{ position:relative; width:368px; height:196px; overflow:hidden; background:#8b9094; display:flex;
        align-items:center; justify-content:center; font-size:34px; font-weight:800; color:{INK}; }}
      .pic .im img {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
      .pic b {{ display:block; font-size:32px; line-height:50px; }}
      .pic .zero {{ position:absolute; right:-18px; bottom:-14px; width:150px; height:92px; border-width:8px;
        font-size:36px; border-radius:14px; }}
      .cd {{ z-index:22; }}
      .cd .n {{ position:absolute; left:80px; top:330px; font-family:{DISP}; font-weight:900; font-size:430px;
        line-height:1; letter-spacing:-.06em; color:{MARK}; white-space:nowrap; }}
      .cd .n span {{ font-size:140px; color:#fff; letter-spacing:-.02em; margin-left:24px; }}
      .cd .c {{ position:absolute; left:96px; top:765px; font-size:54px; font-weight:800; white-space:nowrap; }}
      .tape {{ position:absolute; left:-120px; width:2200px; height:104px; background:{MARK}; color:{INK}; z-index:44;
        font-family:{DISP}; font-weight:900; font-size:60px; line-height:104px; white-space:nowrap; opacity:0; }}
      #one {{ z-index:43; background:rgba(4,20,16,.68); }}
      #one div {{ position:absolute; left:0; right:0; top:270px; text-align:center; font-family:{DISP}; font-weight:900;
        font-size:500px; line-height:1; letter-spacing:-.05em; color:{MARK}; text-shadow:0 0 70px rgba(0,0,0,.75); }}
"""


def prep_clips(out, rows, assets, log=print, reveal=False, wall_sec=6.4):
    """본편 클린 컷에서 편당 1.6초 컷과 정지사진, 1위 모자이크 2단을 뽑는다.
    `_인트로/컷.json` {"품번": 초} 로 시작점을 고른다. null 이거나 본편이 없으면(블러판) 영상을 안 쓴다."""
    import json
    from pathlib import Path
    from section4_cuts import REFRAME, _cut, _dur, _ff
    out, cuts = Path(out), Path(assets) / "cuts"
    cuts.mkdir(parents=True, exist_ok=True)
    f = out / "_인트로" / "컷.json"
    pick = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    res = {}
    for r in rows:
        c = r["code"]
        src = out / c / f"{c}_final.mp4"
        if not src.is_file() or (c in pick and pick[c] is None):
            log(f"  {c}: 영상 없음 → 회색 카드")
            continue
        D = _dur(src)
        at = max(0.0, min(float(pick.get(c, D * .45)), D - 4.5))
        if r["rank"] == 1 and not reveal:          # 1위는 모자이크만 만든다 — 맨얼굴 파일을 남기지 않는다
            mos = []
            z = pick.get("_top_crop")       # 리프레임(1920x1080) 뒤 얼굴 쪽 [가로, 세로, x, y]
            crop = "crop={}:{}:{}:{},scale=1920:1080,".format(*z) if z else ""
            for n in (40, 24):
                d = cuts / f"rc_top_{n}.mp4"
                bw = 1920 // n
                vf = (f"{REFRAME},{crop}eq=gamma=1.9:saturation=1.6,scale={n}:{1080 // bw}:flags=area,"
                      f"scale=1920:1080:flags=neighbor")
                if _cut(src, d, at, 4.4, vf):
                    mos.append(f"assets/cuts/{d.name}")
            res["top"] = mos
            continue
        v, j = cuts / f"rc_{c}.mp4", cuts / f"rc_{c}.jpg"
        if _cut(src, v, at, 4.4 if r["rank"] == 1 else 1.6) and _ff(["-ss", "0.3", "-i", str(v), "-frames:v", "1",
                                          "-vf", "scale=736:-2", "-q:v", "2", str(j)]):
            res[c] = {"v": f"assets/cuts/{v.name}", "j": f"assets/cuts/{j.name}"}
        log(f"  {c}: {at:.1f}초")
    from section4_html_vote import prep_wall
    res["wall"] = prep_wall(assets, [{"cut_b": x["v"]} for x in res.values() if isinstance(x, dict)],
                            sec=wall_sec, log=log)
    return res


def build_intro(rows, lines, total, pool=None, week="이번 주", has_audio=False, has_bgm=False,
                sfx_path=None, clips=None, log=print):
    if len(lines) != 4:
        raise ValueError(f"영수증 인트로 대본은 4줄이어야 합니다(지금 {len(lines)}줄)")
    rows = sorted(rows, key=lambda r: r["rank"])
    clips = clips or {}
    f = facts(rows)
    if not f["top_both"]:
        log("  [!] 1위가 좋아요·싫어요 모두 단독 최다가 아닙니다 — 1번 멘트를 고치세요")
    log(f"  싫어요 0개 {len(f['zeros'])}편 / 전체 {f['n']}편 — 멘트의 편수와 맞는지 확인")
    top, zeros, n = rows[0], f["zeros"][:4], f["n"]
    dur = round(total + 1.6, 2)          # 마지막 1위 폭발 장면 여유
    W = _windows(lines, dur)
    P, js, ev = Paper(), [], []
    bg = ""

    fx = Fx(js, ev)
    video, shake, flash, ring, scan, burst = fx.video, fx.shake, fx.flash, fx.ring, fx.scan, fx.burst

    # 종이
    _header(P, week, pool)
    blot = '<span class="rk">1위</span><span class="smudge">■■■■-■■■</span>'
    P.row(blot, 76)
    h_name = P.h
    P.row(f'<span>좋아요</span><span class="r num">{top["likes"]}</span>', 100, "h2")
    h_like = P.h
    P.row(f'<span>싫어요</span><span class="r num" style="color:{RED}">{top["dislikes"]}</span>', 100, "h2")
    P.dash()
    h_top = P.h
    P.row("싫어요 0개", 70, "h2")
    for k, r in enumerate(zeros):
        P.row(f'<span class="hl" id="hl{k}"></span>'
              f'<span>{r["code"]}<small>{_act(r["actress"])}</small></span>'
              f'<span class="r"><span class="qm" id="qm{k}">?</span></span>', 78)
    P.dash()
    h_zero = P.h
    P.row("계산 순서", 70, "h2")
    h_list = P.h
    for r in reversed(rows[1:]):
        P.row(f'<span class="rk">{r["rank"]}위</span><span>{r["code"]}</span>{_ld(r)}', 66)
    h_end = P.h
    P.row(blot, 90)

    # ① 1위 — 모자이크 얼굴이 화면 전체, 숫자가 쿵쿵 박힌다
    ps = _pieces(lines[0])
    t_like, t_dis, e1 = ps[-2][1], ps[-1][1], W[0][1]
    mos = clips.get("top") or []
    if mos:
        bg += ('<div class="full" id="m1">' + video(mos[0], 0, t_dis, 1)
               + video(mos[-1], t_dis, e1 - t_dis, 2) + '<div class="shade" style="opacity:.6"></div></div>')
        js.append(f"tl.fromTo('#m1', {{ scale: 1.35 }}, {{ scale: 1.02, duration: {e1:.2f}, ease: 'power1.out' }}, 0);")
        js.append(f"tl.set('#m1', {{ opacity: 0 }}, {e1:.2f});")
    P.feed(0.05, 0.6, h_name)
    P.feed(t_like, 0.25, h_like)
    P.feed(t_dis, 0.25, h_top)
    s1 = _say(1, W[0], '<div class="mid" id="k1" style="font-size:150px">이번 주 <em>1위</em></div><div class="pair">'
              f'<div id="b1"><div class="big" style="font-size:290px" id="n1">{top["likes"]}</div><div class="k">좋아요 1등</div></div>'
              f'<div id="b2"><div class="big" style="font-size:290px"><em>{top["dislikes"]}</em></div>'
              f'<div class="k">싫어요도 1등</div></div></div>')
    js.append(_slam("#k1", 0.12, 2.2))
    flash(".wht", 0.26, .7)
    shake(0.27, 14)
    ev.append(("stamp", .25, .3))
    for e, t, x in (("#b1", t_like, 330), ("#b2", t_dis, 720)):
        js.append(_slam(e, t, 3))
        ev.append(("stamp", t + .13, .35))
        ring(x, 560, t + .14)
        shake(t + .15, 24)
    flash(".wht", t_like + .15, .5)
    flash(".hot", t_dis + .15, .75, .35)
    js.append(f"tl.to('#cam', {{ scale: 1.05, duration: {max(.3, e1 - t_dis - .2):.2f}, ease: 'none' }}, {t_dis + .15:.2f});")

    # ② 싫어요 0개 — 네 편 사진이 한 장씩 날아와 붙는다
    st, d = W[1]
    scan(st)
    js.append(f"tl.set('#cam', {{ scale: 1 }}, {st:.2f});")
    P.feed(st, min(0.6, d * .25), h_zero)
    s2 = _say(2, W[1], '<div class="mid" id="z0" style="margin-top:-80px">싫어요 <em style="font-size:190px">0개</em></div>')
    js.append(_slam("#z0", st + .08, 2.4))
    ev.append(("stamp", st + .2, .3))
    shake(st + .22, 12)
    if clips.get("wall"):
        bg += '<div class="full" id="wl">' + video(clips["wall"], st, d, 2) + '<div class="shade"></div></div>'
        js.append(f"tl.fromTo('#wl', {{ opacity: 1, scale: 1.2 }}, {{ scale: 1, duration: {d:.2f}, ease: 'power2.out', "
                  f"immediateRender: false }}, {st:.2f});")
        js.append(f"tl.set('#wl', {{ opacity: 0 }}, {st + d:.2f});")
    pics = ""
    for k, r in enumerate(zeros):
        cl = clips.get(r["code"])
        im = f'<img src="{cl["j"]}" />' if cl else "본편에서 확인!"
        x, y, rot = 90 + (k % 2) * 440, 350 + (k // 2) * 272, (-4, 3, 3, -3)[k]
        t = st + d * .26 + k * max(.2, d * .14)
        pics += (f'<div class="pic" id="pc{k}" style="left:{x}px;top:{y - 10}px"><div class="im">{im}</div>'
                 f'<b>{r["code"]}</b><div class="stamp zero" id="zr{k}">0개</div></div>')
        js.append(f"tl.fromTo('#pc{k}', {{ x: {1300 if k % 2 else -900}, y: -260, rotation: {rot * 9}, scale: 1.7 }}, "
                  f"{{ x: 0, y: 0, rotation: {rot}, scale: 1, duration: .24, ease: 'power3.in', immediateRender: false }}, {t - .24:.2f});")
        js.append(f"tl.set('#pc{k}', {{ opacity: 0 }}, 0);")
        js.append(f"tl.set('#pc{k}', {{ opacity: 1 }}, {t - .24:.2f});")
        js.append(_slam(f"#zr{k}", t + .05, 2.6, -8, .12))
        js.append(f"tl.fromTo('#hl{k}', {{ scaleX: 0 }}, {{ scaleX: 1, duration: .2, ease: 'power2.inOut' }}, {t:.2f});")
        ev += [("whoosh", t - .26, .24), ("stamp", t, .25)]
        shake(t, 9, 5)
    s2 += (f'      <div id="pics" class="clip pics" data-start="{st}" data-duration="{W[1][1]}" '
           f'data-track-index="27">{pics}</div>\n')

    # ③ 왜? — 네 편이 화면 가득 번갈아 나오고 물음표가 박힌다
    st, d = W[2]
    scan(st)
    use = [clips[r["code"]]["v"] for r in zeros if r["code"] in clips]
    step = min(1.5, d / max(1, len(use)))
    for k, src in enumerate(use):
        t, dd = st + k * step, (step if k < len(use) - 1 else d - k * step)
        bg += (f'<div class="pane" id="w{k}">' + video(src, t, min(dd, 1.6), 3) + '<div class="shade"></div></div>')
        js.append(f"tl.fromTo('#w{k}', {{ opacity: 1, scale: 1.16 }}, {{ scale: 1.02, duration: {dd:.2f}, ease: 'power2.out', "
                  f"immediateRender: false }}, {t:.2f});")
        js.append(f"tl.set('#w{k}', {{ opacity: 0 }}, {t + dd:.2f});")
        if k:
            flash(".wht", t, .55, .16)
            ev.append(("click", t, .06))
    s3 = _say(3, W[2], '<div class="mid" id="why" style="font-size:140px">그런데 왜<br><em>1위가 아닐까?</em></div>')
    js.append(_slam("#why", st + .06, 2.2))
    ev.append(("stamp", st + .18, .3))
    shake(st + .2, 14)
    js.append(f"tl.fromTo('#cam', {{ scale: 1 }}, {{ scale: 1.13, duration: {d - .05:.2f}, ease: 'power1.inOut', immediateRender: false }}, {st:.2f});")
    for k in range(len(zeros)):
        t = st + .4 + k * .2
        js.append(_slam(f"#qm{k}", t, 4))
        ev.append(("stamp", t + .13, .16))
        shake(t + .14, 8, 4)

    # ④ 순위마다 전체 화면 컷이 넘어가고, 1위에서 용지가 터진다
    st, d = W[3]
    scan(st)
    js.append(f"tl.set('#cam', {{ scale: 1 }}, {st:.2f});")
    t_run, t_jam = st + .2, dur - 1.5
    P.feed(st, .18, h_list)
    P.feed(t_run, t_jam - t_run, h_end, steps=(n - 1) * 4)
    P.feed(t_jam, .12, h_end + 46)
    step, cd = (t_jam - t_run) / (n - 1), ""
    for k, r in enumerate(reversed(rows[1:])):
        t = (t_run + k * step) if k else st
        dd = t_run + (k + 1) * step - t
        cl = clips.get(r["code"])
        bg += (f'<div class="pane" id="f{k}">' + (video(cl["v"], t, dd, 4) if cl else '<div class="gray"><p>본편에서 확인!</p></div>')
               + '<div class="shade lo"></div></div>')
        cd += (f'      <div id="cd{k}" class="clip cd" data-start="{t:.3f}" data-duration="{dd:.3f}" data-track-index="24">'
               f'<div class="n">{r["rank"]}<span>위</span></div><div class="c">{r["code"]}</div></div>\n')
        js.append(f"tl.fromTo('#f{k}', {{ opacity: 1, scale: 1.2 }}, {{ scale: 1.03, duration: {dd:.3f}, ease: 'power3.out', "
                  f"immediateRender: false }}, {t:.3f});")
        js.append(f"tl.set('#f{k}', {{ opacity: 0 }}, {t + dd:.3f});")
        js.append(f"tl.from('#cd{k} .n', {{ x: {-220 if k % 2 else 260}, scale: 1.25, duration: {min(.13, dd * .55):.3f}, ease: 'expo.out' }}, {t:.3f});")
        ev.append(("click", t, .06))
    js.append(f"tl.fromTo('#cam', {{ scale: 1 }}, {{ scale: 1.07, duration: {t_jam - t_run:.2f}, ease: 'power2.in', immediateRender: false }}, {t_run:.2f});")

    if mos:
        bg += '<div class="full" id="m2">' + video(mos[0], t_jam, dur - t_jam, 5) + '<div class="shade"></div></div>'
        js.append(f"tl.fromTo('#m2', {{ opacity: 1, scale: 1 }}, {{ scale: 1.3, duration: {dur - t_jam:.2f}, ease: 'power2.in', immediateRender: false }}, {t_jam:.2f});")
    one = (f'      <div id="one" class="clip" data-start="{t_jam:.2f}" data-duration="{dur - t_jam:.2f}" '
           f'data-track-index="25"><div id="o1">1위</div></div>\n')
    js.append(_slam("#o1", t_jam + .04, 3.4))
    js.append(f"tl.to('#o1', {{ scale: 1.14, duration: {dur - t_jam - .5:.2f}, ease: 'none' }}, {t_jam + .22:.2f});")
    for i, (y, rot, sgn) in enumerate(((150, -5, -1), (800, 4, 1))):
        fx.over += f'<div class="tape" id="tp{i}" style="top:{y}px">{"용지 걸림  //  1위 출력 불가  //  " * 4}</div>'
        js.append(f"tl.fromTo('#tp{i}', {{ x: {2100 * sgn}, rotation: {rot}, opacity: 1 }}, {{ x: 0, rotation: {rot}, duration: .26, "
                  f"ease: 'expo.out', immediateRender: false }}, {t_jam + .22 + i * .1:.2f});")
        js.append(f"tl.to('#tp{i}', {{ x: {-70 * sgn}, duration: {dur - t_jam - .62:.2f}, ease: 'none' }}, {t_jam + .5 + i * .1:.2f});")
    burst(t_jam + .06, 44, 1000)
    flash(".hot", t_jam, .95, .45)
    shake(t_jam + .17, 38, 16)
    js.append("const pm = { v: 0 }, pE = document.getElementById('pmsg');")
    js.append("const pU = () => { pE.textContent = pm.v > .5 ? '용지 걸림' : '출력 중'; };")
    js.append(f"tl.to(pm, {{ v: 1, duration: 0.02, ease: 'none', onUpdate: pU }}, {t_jam:.2f});")
    js.append(f"tl.to('#led', {{ backgroundColor: '#ff4b4b', duration: 0.02 }}, {t_jam:.2f});")
    ev += [("jam", t_jam + .1, .8), ("boom", t_jam + .12, .9), ("tear", t_jam, .3), ("whoosh", dur - .5, .45)]
    js.append(f"tl.to('#cam', {{ scale: 1.5, duration: .4, ease: 'power3.in' }}, {dur - .42:.2f});")
    js.append(f"tl.to('#flash', {{ opacity: 1, duration: 0.18, ease: 'power2.in' }}, {dur - 0.18:.2f});")

    caps, cj = _caps(lines)
    body = ('      <div id="cam"><div class="shk">' + bg + "\n" + P.render(dur) + _printer(dur, "출력 중")
            + '</div></div>\n      <div class="shk" id="txt">' + s1 + s2 + s3 + cd + fx.over + one
            + '<div class="hot"></div><div class="wht"></div><div id="scan"></div></div>\n'
            + _head(week, dur) + caps
            + f'      <div id="flash" class="clip" data-start="0" data-duration="{dur}" data-track-index="60"></div>\n')
    # 배경 판은 첫 컷 말고는 숨긴 채 시작한다
    hide = "tl.set(" + repr([f"#{x}" for x in re.findall(r'class="(?:pane|full)" id="(\w+)"', bg) if x != "m1"]) + ", { opacity: 0 }, 0);"
    if sfx_path:
        make_sfx(sfx_path, P.sfx + ev, dur)
    return _page(body, [hide] + P.js + js + cj, dur, has_audio, has_bgm, bool(sfx_path), CSS_IN)


# ────────────────────────────────────────────────────────── 아웃트로

def build_outro(rows, lines, total, tail=5.0, week="이번 주", prev_n=None, pool=None,
                has_audio=False, has_bgm=False, sfx_path=None, clips=None):
    if len(lines) != 4:
        raise ValueError(f"영수증 아웃트로 대본은 4줄이어야 합니다(지금 {len(lines)}줄)")
    rows = sorted(rows, key=lambda r: r["rank"])
    top, n = rows[0], len(rows)
    dur = round(total + tail, 2)
    W = _windows(lines, dur)
    P, js, ev = Paper(), [], []
    clips = clips or {}
    fx, bg = Fx(js, ev), ""

    def back(eid, src, st, d, track, opa=1.0):
        """장면 뒤에 영상 한 판 — 살짝 당겨지며 시작한다."""
        if not src:
            return ""
        js.append(f"tl.fromTo('#{eid}', {{ opacity: 1, scale: 1.2 }}, {{ scale: 1.02, duration: {d:.2f}, "
                  f"ease: 'power2.out', immediateRender: false }}, {st:.2f});")
        js.append(f"tl.set('#{eid}', {{ opacity: 0 }}, {st + d:.2f});")
        return (f'<div class="full" id="{eid}">' + fx.video(src, st, d, track)
                + f'<div class="shade" style="opacity:{opa}"></div></div>')

    # ① 마저 찍고 뜯는다
    st, d = W[0]
    _header(P, week, pool)
    for r in reversed(rows[1:]):
        P.row(f'<span class="rk">{r["rank"]}위</span><span>{r["code"]}</span>{_ld(r)}', 46, "it lst")
    h0 = P.h
    P.row(f'<span class="hl" id="h1"></span><span class="rk">1위</span>'
          f'<span>{top["code"]}</span>{_ld(top)}', 72, "it top")
    P.dash(20)
    P.row(f'<span>합계</span><span class="r">{n}편</span>', 74, "h1 sum")
    P.pad(18)
    P.js.append(f"tl.set('#paper', {{ y: {SLOT_Y - h0} }}, 0);")
    P.out = h0
    P.feed(0.2, 0.55, P.h)
    js.append("tl.fromTo('#h1', { scaleX: 0 }, { scaleX: 1, duration: 0.25, ease: 'power2.inOut' }, 0.8);")
    t_tear = st + d - 0.55
    js.append(f"tl.to('#paper', {{ y: {-P.h - 160}, rotation: 5, duration: 0.45, ease: 'power3.in' }}, {t_tear:.2f});")
    js.append(f"tl.to('#printer', {{ y: 260, duration: 0.35, ease: 'power3.in' }}, {t_tear + 0.12:.2f});")
    ev.append(("tear", t_tear, 0.38))
    bg += back("g1", clips.get("wall"), st, d, 1)
    fx.flash(".wht", .02, .9, .3)
    fx.shake(.24, 20)
    fx.ring(420, 420, .22)
    fx.burst(t_tear + .02, 36, 900)
    fx.shake(t_tear, 24, 9)
    ev.append(("stamp", .2, .35))
    s1 = _say(1, W[0], f'<div class="mid" id="done" style="font-size:190px">{n}편<br><em>계산 끝</em></div>')
    js.append(_slam("#done", .08, 2.6))

    # ② 좋아요였나 싫어요였나
    st, d = W[1]
    ps = _pieces(lines[1])
    tc = [ps[1][1], ps[2][1]] if len(ps) > 3 else [st + .5, st + 1.1]
    t3 = ps[-1][1]
    s2 = f"""      <div id="s2" class="clip sc" data-start="{st}" data-duration="{d}" data-track-index="21">
        <div class="vs"><div class="card" id="c1"><b>{top["likes"]}</b><span>좋아요</span></div>
          <div class="card no" id="c2"><b>{top["dislikes"]}</b><span>싫어요</span></div></div>
        <div class="cmt" id="cmt"><i></i><span>1위는 어느 쪽이었나요?</span><u id="cur"></u></div>
      </div>\n"""
    top_clip = clips.get(top["code"])
    bg += back("g2", top_clip["v"] if top_clip else clips.get("wall"), st, min(d, 4.4), 2, .75)
    fx.scan(st)
    for k, t in enumerate(tc):
        hit = max(t, st + 0.7 + k * .1)
        fx.ring(340 + k * 570, 430, hit)
        fx.shake(hit, 16, 6)
        fx.flash(".hot" if k else ".wht", hit, .45)
        # 카드는 씬 시작에 바로 깔고(빈 화면 방지), 말이 나올 때 한 번 튄다
        js.append(f"tl.from('#c{k + 1}', {{ y: 1100, rotation: {-9 + 18 * k}, duration: 0.42, "
                  f"ease: 'back.out(1.2)' }}, {st + 0.05 + k * .18:.2f});")
        js.append(f"tl.to('#c{k + 1}', {{ scale: 1.09, duration: 0.13, ease: 'power2.out', "
                  f"yoyo: true, repeat: 1 }}, {max(t, st + 0.7 + k * .1):.2f});")
        ev.append(("stamp", max(t, st + 0.7 + k * .1), 0.2))
    js.append(f"tl.from('#cmt', {{ y: 60, opacity: 0, duration: 0.3, ease: 'power3.out' }}, {t3 - 0.1:.2f});")
    js.append(f"tl.fromTo('#cur', {{ opacity: 1 }}, {{ opacity: 0, duration: 0.3, ease: 'steps(1)', "
              f"yoyo: true, repeat: {max(1, int((st + d - t3) / 0.3))} }}, {t3:.2f});")

    # ③ 도장 셋
    st, d = W[2]
    ps = _pieces(lines[2])
    t_h = ps[1][1] if len(ps) > 2 else st + d * .3
    s3 = f"""      <div id="s3" class="clip sc" data-start="{st}" data-duration="{d}" data-track-index="22">
        <div class="sheet3" id="sh3"><div class="h1">도장 세 개</div><div class="sm">다음 주 영수증 예약</div>
          <div class="sts"><div class="stamp" id="t1">좋아요</div><div class="stamp" id="t2">하이프</div>
          <div class="stamp sub" id="t3">구독</div></div></div>
      </div>\n"""
    js.append(f"tl.from('#sh3', {{ y: 1000, duration: 0.4, ease: 'expo.out' }}, {st:.2f});")
    bg += back("g3", clips.get("wall"), st, d, 3)
    fx.scan(st)
    for e, t, rot in (("#t1", t_h + 0.1, -7), ("#t2", t_h + 0.7, 5), ("#t3", ps[-1][1] + 0.1, -5)):
        js.append(_slam(e, t, 3.6, rot))
        fx.shake(t + .14, 24 if e == "#t3" else 14)
        fx.ring({"#t1": 592, "#t2": 960, "#t3": 1328}[e], 500, t + .14)
        if e == "#t3":
            fx.flash(".hot", t + .14, .6, .3)
            fx.burst(t + .14, 30, 1000)
        ev.append(("stamp", t + 0.13, 0.3))

    # ④ 지난주
    st, d = W[3]
    bg += back("g4", clips.get("wall"), st, d, 4)
    fx.scan(st)
    js.append(f"tl.fromTo('#slot', {{ scale: 1 }}, {{ scale: 1.03, duration: .16, ease: 'power2.out', yoyo: true, "
              f"repeat: 1, immediateRender: false }}, {st + .58:.2f});")
    ev.append(("stamp", st + .42, .3))
    fx.shake(st + .45, 14)
    big = f"TOP <em>{prev_n}</em>" if prev_n else "<em>다시 보기</em>"
    s4 = f"""      <div id="s4" class="clip sc" data-start="{st}" data-duration="{d}" data-track-index="23">
        <div class="last" id="lt"><div class="k">지난주 랭킹</div><div class="big">{big}</div>
          <svg id="arw" width="360" height="90" viewBox="0 0 360 90"><path d="M8 45H330M290 10l42 35-42 35" fill="none" stroke="{MARK}" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
        <div class="slot" id="slot"><svg width="110" height="126" viewBox="0 0 110 126"><path d="M6 6l98 57-98 57z" fill="{INK}"/></svg></div>
      </div>\n"""
    js.append(f"tl.from('#lt', {{ x: -60, opacity: 0, duration: 0.35, ease: 'power3.out' }}, {st + 0.05:.2f});")
    js.append(f"tl.from('#slot', {{ y: -760, duration: 0.45, ease: 'back.out(1.2)' }}, {st + 0.1:.2f});")
    js.append(f"tl.fromTo('#arw', {{ x: 0 }}, {{ x: 34, duration: 0.45, ease: 'sine.inOut', yoyo: true, "
              f"repeat: {max(1, int((d - 1.2) / 0.45))} }}, {st + 0.6:.2f});")

    caps, cj = _caps(lines)
    ids = re.findall(r'<div class="full" id="(\w+)"', bg)
    js.insert(0, "tl.set(" + repr([f"#{x}" for x in ids if x != "g1"] or ["#scan"]) + ", { opacity: 0 }, 0);")
    body = ('      <div id="cam">' + bg + '</div>\n      <div class="shk" id="txt">'
            + P.render(W[0][1]) + _printer(W[0][1], "계산 완료") + s1 + s2 + s3 + s4 + fx.over
            + '<div class="hot"></div><div class="wht"></div><div id="scan"></div></div>\n' + caps + _head(week, dur))
    if sfx_path:
        make_sfx(sfx_path, P.sfx + ev, dur)
    return _page(body, P.js + js + cj, dur, has_audio, has_bgm, bool(sfx_path), CSS_IN + CSS_OUT)
