"""Dynamic public page renderers (index waterfall and archive)."""
from __future__ import annotations

from zpd import config, db
from zpd.renderers.common import esc, note_card_html, num_cn, render_foot, render_head
from zpd.services import themes


def render_index(date: str) -> str | None:
    cards = db.cards(date)
    if not cards:
        return None
    day, cn, dot = db.day_parts(date)
    total = len(cards)
    jd = [c for c in cards if c.get("kind") == "jd"]
    lit = [c for c in cards if c.get("kind") == "lit"]
    bw = [c for c in cards if c.get("kind") == "bookwall"]
    s36 = [c for c in cards if c.get("kind") == "s36"]
    rss = [c for c in cards if c.get("kind") == "rss"]

    visual = themes.get_visual_theme()
    tagline = visual.get("site_tagline") or (
        "19 世纪俄国文学深读：8 位作家、16 部作品单篇拆解 + 4 篇横向专题。每篇按档案、创作背景、故事主线、三个名场面、人物关系思维导图与今天的回响展开。"
    )

    chips = [
        f'<button type="button" class="chip on" data-filter="all">全部 <em>{total}</em></button>',
    ]
    if lit:
        chips.append(f'<button type="button" class="chip" data-filter="lit">俄国文学 · 深读 <em>{len(lit)}</em></button>')
    if bw:
        chips.append(f'<button type="button" class="chip" data-filter="bookwall">书墙 · 精读 <em>{len(bw)}</em></button>')
    if jd:
        chips.append(f'<button type="button" class="chip" data-filter="jd">每日精读 <em>{len(jd)}</em></button>')
    if s36:
        chips.append(f'<button type="button" class="chip" data-filter="s36">旧 · 每日六问 <em>{len(s36)}</em></button>')
    if rss:
        chips.append(f'<button type="button" class="chip" data-filter="rss">旧 · RSS 18源 <em>{len(rss)}</em></button>')

    out = [render_head(title=f"今日 · {total} 篇 · {config.SITE_NAME} 第 {day} 天", day=day, dot=dot, active="today")]
    out.append(f"""
  <section class="feed-head">
    <div class="kicker">ZPD·DAILY — 第 {day} 天 · {cn} · 俄国文学深读 + 书墙精读 · {total} 篇</div>
    <h1>今天，读<span class="accent">{num_cn(total)}篇</span>俄国文学与书墙深读</h1>
    <p class="subtitle">{esc(tagline)}</p>
    <div class="feed-pills">
      <span><b>第 {day} 天</b> · {dot}</span>
      <span>今日专栏 · <b>{total}</b> 篇</span>
      <span>俄国文学 <b>{len(lit)}</b> 篇 · 书墙 <b>{len(bw)}</b> 篇</span>
      <span>每篇一幅 <b>思维导图</b></span>
      <span>先查史实，再讲故事，不写鸡汤</span>
    </div>
  </section>

  <div class="channelbar" role="tablist" aria-label="频道">
    {chr(10).join("    " + c for c in chips).strip()}
  </div>
  <span class="anchor" id="lit"></span><span class="anchor" id="bookwall"></span><span class="anchor" id="jd"></span><span class="anchor" id="s36"></span><span class="anchor" id="rss"></span>
  <div class="waterfall" id="feed">
""")
    out.extend(note_card_html(c) for c in cards)
    out.append("  </div>\n")
    out.append(f"""
  <div class="daily-note">
    <h3>怎么读</h3>
    <p>每篇按六段拆：作家与作品档案、创作背景、剥壳后的故事主线、三个经典名场面、人物关系思维导图、今天的回响。史实、年份和情节都先核对再写，宁可不写也不编。</p>
    <p>编辑规则见 <a href="prompt.html">编辑规则页</a>，读法见 <a href="about.html">怎么读</a>，往日见 <a href="archive.html">往期归档</a>，主题与文章管理见 <a href="/admin">管理后台</a>，全部文件在 <a href="{config.GITHUB_REPO_URL}" target="_blank" rel="noopener">GitHub</a>。</p>
  </div>
</main>
<script src="assets/feed.js"></script>
""")
    out.append(render_foot(day=day, iso=date))
    return "\n".join(out)


def render_archive() -> str:
    dates = list(reversed(db.list_dates()))
    total = sum(d["count"] for d in dates)
    day = f"{db.day_of(dates[0]['date']):03d}" if dates else "001"
    dot = db.day_parts(dates[0]["date"])[2] if dates else ""

    blocks: list[str] = []
    for d in dates:
        date = d["date"]
        cards = db.cards(date)
        dnum, date_cn, date_dot = db.day_parts(date)
        rows: list[str] = []
        for c in cards:
            kk = c.get("kind")
            kind = (
                "俄国文学 · " + ("作品拆解" if (c.get("subtype") or "work") == "work" else "横向专题")
                if kk == "lit"
                else (
                    "书墙 · 精读"
                    if kk == "bookwall"
                    else (
                        "每日精读"
                        if kk == "jd"
                        else ("系列一 · 六问" if kk == "s36" else "系列二 · " + str(c.get("source", "RSS")))
                    )
                )
            )
            tags = "".join(f"<span>{esc(t)}</span>" for t in (c.get("tags") or [])[:4])
            rows.append(f"""    <li class="entry">
      <div class="d">{int(c.get('seq', 0)):02d} / {len(cards)}<small>{esc(kind)}</small></div>
      <div>
        <h3><a href="{esc(c['file'])}">{esc(c['title'])}</a></h3>
        <p>{esc(c.get('subtitle') or '')}</p>
        <div class="entry-tags">{tags}</div>
      </div>
      <a class="go" href="{esc(c['file'])}">阅读 →</a>
    </li>""")
        blocks.append(
            f'  <div class="series-head"><span class="series-no">{date_dot}</span>'
            f'<h2>第 {dnum} 天 · {len(cards)} 篇</h2>'
            f'<span class="series-note">{esc(date_cn)}</span></div>\n'
            f'  <ol class="entries">\n' + "\n".join(rows) + "\n  </ol>"
        )

    head = render_head(title=f"往期归档 · {config.SITE_NAME}", day=day, dot=dot, active="archive")
    return (
        head
        + f"""
  <section class="masthead">
    <div>
      <div class="kicker">ARCHIVE — 共 {len(dates)} 天 · {total} 篇 · 俄国文学深读</div>
      <h1>往期<span class="accent">归档</span></h1>
      <p class="subtitle">按天分组：19 世纪俄国文学 8 位作家、16 部作品单篇拆解 + 4 篇横向专题，每篇附人物关系思维导图。</p>
      <div class="meta-row"><span id="archiveCount">共 {len(dates)} 天 · {total} 篇</span><span>最新：{dot}</span></div>
    </div>
  </section>
"""
        + "\n".join(blocks)
        + """
  <p class="empty-note">每天 08:50 自动更新：按清单顺序产出 1 篇俄国文学深读（16 篇作品拆解 + 4 篇横向专题）。</p>
</main>
"""
        + render_foot(day=day, iso=dates[0]["date"] if dates else config.today_str())
    )
