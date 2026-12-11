"""Render aggregate results as a self-contained HTML document."""

from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile


AUC_NEAR_CHANCE_MARGIN = .1
SILHOUETTE_NEAR_ZERO_MARGIN = .2


STYLES = """
:root{color-scheme:light;--ink:#152a36;--muted:#485e69;--paper:#f3f6f6;--line:#d9e4e5;--teal:#00665f;--pale:#e6f3ef;--navy:#102e3b;--warn:#fff2d9}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.65 'Yu Gothic UI','Meiryo','Hiragino Sans',sans-serif;overflow-wrap:anywhere}a{color:var(--teal);text-underline-offset:.2em}a:focus-visible,button:focus-visible,summary:focus-visible{outline:2px solid #087e78;outline-offset:3px}
.wrap{max-width:1560px;margin:auto;padding-inline:clamp(16px,4.5vw,56px)}header{background:var(--navy);color:#fff;padding-block:44px 38px;border-bottom:5px solid #61c3aa}header p{margin:0;color:#c6e2e1}h1{font-size:clamp(28px,4.4vw,48px);line-height:1.23;margin:7px 0 14px;letter-spacing:.01em}nav{background:white;border-bottom:1px solid var(--line)}nav .wrap{display:flex;flex-wrap:wrap;gap:7px 22px;padding-block:12px}nav a{font-weight:700;text-decoration:none}nav a:hover{text-decoration:underline}
main{padding-block:24px 52px}section{scroll-margin-top:1.5rem;margin-top:24px;background:#fff;border:1px solid var(--line);border-radius:15px;padding:clamp(15px,3vw,31px)}h2{font-size:clamp(23px,3vw,32px);line-height:1.25;margin:0 0 12px}h3{font-size:18px;margin:23px 0 8px}p{margin:8px 0 12px}.muted,.caption{color:var(--muted)}.caption{font-size:.9rem}.metric-grid,.two-col,.group-grid{display:grid;gap:12px}.metric-grid{grid-template-columns:repeat(auto-fit,minmax(165px,1fr));margin:16px 0}.two-col{grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr))}.group-grid{grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr))}.metric,.panel{padding:14px 16px;background:#f6f9f9;border:1px solid var(--line);border-radius:9px}.metric strong{display:block;color:var(--navy);font-size:1.65rem;line-height:1.35;font-variant-numeric:tabular-nums}.metric span{display:block}.metric small{color:var(--muted)}.panel h3,.panel h4{margin:0 0 8px}.panel dl{margin:0}.panel dt{font-weight:700;margin-top:8px}.panel dd{margin:0;color:var(--muted)}.callout{border-left:4px solid #ba790c;padding:10px 14px;margin:14px 0;background:var(--warn);border-radius:0 7px 7px 0}
.bar-list{display:grid;gap:7px}.bar-row{display:grid;grid-template-columns:minmax(110px,1.2fr) minmax(28px,1fr) 42px;gap:8px;align-items:center;font-size:.93rem}.bar-bg{height:9px;border-radius:5px;background:#e8efef}.bar-fill{display:block;height:100%;width:var(--fill);border-radius:5px;background:#127f72}.bar-number{text-align:right;font-variant-numeric:tabular-nums}
.scroller{overflow:auto;margin:9px 0 14px;border:1px solid var(--line);border-radius:8px}table{border-collapse:collapse;width:100%;font-size:.92rem;line-height:1.5}th,td{padding:8px 10px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}thead th{background:#eaf2f2;color:var(--navy)}tbody tr:last-child td,tbody tr:last-child th{border-bottom:0}tbody tr:nth-child(even){background:#f8faf9}table button{cursor:pointer;border:none;background:none;color:inherit;padding:0;font:inherit;font-weight:700;text-align:left}th[aria-sort=ascending] button::after{content:' ↑'}th[aria-sort=descending] button::after{content:' ↓'}.number{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.heatmap th:not(:first-child),.heatmap td{text-align:center;min-width:83px}.heatmap tbody th{background:#f5f9f8;min-width:130px}.heatmap td{background:hsl(164 40% var(--tone));color:#103a35;font-weight:700;cursor:help}.pair-table{min-width:750px}.leaf-table{min-width:560px}.cell-main{font-weight:700}.cell-note{display:block;color:var(--muted);font-size:.83rem}
details{margin:12px 0;border:1px solid var(--line);border-radius:8px;padding:10px 13px}summary{cursor:pointer;color:var(--teal);font-weight:700}details[open] summary{margin-bottom:9px}
.tree{--tree-line:#8eaba9;--tree-gap:14px;padding:13px;background:#f5f9f8;border-radius:8px;overflow:auto}
.tree ul{list-style:none;display:flex;justify-content:center;gap:var(--tree-gap);margin:0;padding:0;min-width:max-content}
.tree ul ul{padding-top:12px;position:relative;margin-top:14px}
.tree ul ul::before{content:'';position:absolute;left:50%;top:-14px;height:14px;border-left:1px solid var(--tree-line)}
.tree li{display:flex;flex-direction:column;align-items:center;position:relative}
.tree ul ul>li::before{content:'';position:absolute;top:-12px;width:calc(50% + var(--tree-gap) / 2);height:12px;border-top:1px solid var(--tree-line)}
.tree ul ul>li:first-child::before{left:50%;border-left:1px solid var(--tree-line)}
.tree ul ul>li:last-child::before{right:50%;border-right:1px solid var(--tree-line)}
.tree-branch{position:relative;margin-bottom:9px;padding:2px 9px;border:1px solid #b6ccca;border-radius:999px;background:var(--pale);color:var(--teal);font-size:.84rem;font-weight:700}
.tree-branch::after{content:'';position:absolute;top:100%;left:50%;height:10px;border-left:1px solid var(--tree-line)}
.tree-node{width:149px;padding:8px;border:1px solid #b6ccca;border-radius:7px;background:#fff;text-align:center;font-size:.85rem}
.tree-node strong,.tree-node span{display:block}.tree-node span{font-variant-numeric:tabular-nums}.tree-node.leaf{background:var(--pale)}
.tree-condition{position:relative;margin-top:10px;padding:2px 6px;max-width:220px;text-align:center;font-size:.86rem;font-weight:700}
.tree-condition::before{content:'';position:absolute;bottom:100%;left:50%;height:10px;border-left:1px solid var(--tree-line)}
.tree > .tree-root{width:max-content;min-width:100%}
.scoreline{background:var(--pale);padding:8px 13px;border-radius:7px}.skip{position:absolute;left:12px;top:-200px;background:white;padding:8px}.skip:focus{top:12px}
.scroller:has(.pair-table){max-height:clamp(320px,54vh,570px)}.pair-table thead th{position:sticky;top:0}.similarity meter{width:76px;margin-right:6px;accent-color:var(--teal)}
nav{position:sticky;top:0;z-index:2}nav .wrap{gap:5px}nav a{padding:6px 11px;border-radius:6px;color:var(--navy)}nav a[aria-current=page]{background:var(--teal);color:white}
main section{margin-top:0}main section+section{margin-top:18px}main section[hidden]{display:none}main section[hidden]+section{margin-top:0}
.lead{font-size:clamp(16px,2.25vw,21px);color:var(--muted);line-height:1.55;margin-bottom:16px}
.method-links,.explainer{display:grid;gap:12px;margin:16px 0}.method-links{grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))}.explainer{grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr))}
.method-links a{display:block;padding:13px 15px;border:1px solid var(--line);border-radius:9px;background:#f6f9f9;text-decoration:none}.method-links a:hover{border-color:var(--teal);background:var(--pale)}.method-links strong,.method-links span{display:block}.method-links span{color:var(--muted);margin-top:3px}
.explainer p,.reading p{margin:6px 0 8px}.explainer p:last-child,.reading p:last-child{margin-bottom:0}.reading{padding:clamp(14px,2.5vw,22px);margin:16px 0;background:#ecf6f3;border:1px solid #cbe5df;border-radius:10px}.reading h3,.reading h4{margin:0 0 8px}.reading h4{font-size:1rem}.reading .two-col>div+div{border-left:1px solid #cbe5df;padding-left:14px}.reading .metric-grid{margin:12px 0}.reading .metric{background:#fff}
.branch-steps{display:flex;flex-wrap:wrap;gap:6px 12px;margin:10px 0;padding:0;list-style:none}.branch-steps li{padding:4px 10px;background:#fff;border:1px solid #cbe5df;border-radius:6px;font-weight:700}
@media(max-width:780px){.reading .two-col>div+div{border-left:0;border-top:1px solid #cbe5df;padding:10px 0 0}}
@media print{body,section{background:white}header{color:#152a36;background:white;border-color:#152a36}header p{color:#152a36}nav{display:none}section{margin-top:12px}.tree,.scroller{overflow:visible}.wrap{max-width:none;padding:0}table{font-size:10pt}}
"""

SCRIPT = """
const pages = new Map(Array.from(document.querySelectorAll('main [data-page]'), page => [page.id, page]));
const nav = document.querySelector('nav');
const navigation = nav.querySelectorAll('a[href^="#"]');
const main = document.getElementById('main');
let activePage;

function showPage(focusHeading) {
  activePage = pages.get(window.location.hash.slice(1)) || pages.get('overview');
  for (const page of pages.values()) {
    page.hidden = page !== activePage;
  }
  for (const link of navigation) {
    if (link.hash === '#' + activePage.id) {
      link.setAttribute('aria-current', 'page');
    } else {
      link.removeAttribute('aria-current');
    }
  }
  if (focusHeading) {
    activePage.querySelector('h2').focus({preventScroll: true});
  }
  if (focusHeading || pages.has(window.location.hash.slice(1))) {
    main.style.scrollMarginTop = nav.getBoundingClientRect().height + 'px';
    main.scrollIntoView({block: 'start', behavior: 'instant'});
  }
}

document.querySelector('.skip').addEventListener('click', event => {
  event.preventDefault();
  activePage.querySelector('h2').focus();
});
window.addEventListener('hashchange', () => showPage(true));
showPage(false);

document.querySelectorAll('th button[data-sort]').forEach(button => {
  button.addEventListener('click', () => {
    const heading = button.closest('th');
    const table = heading.closest('table');
    const column = heading.cellIndex;
    const numeric = button.dataset.sort === 'number';
    const descending = heading.getAttribute('aria-sort') === 'ascending';
    const body = table.tBodies[0];
    const rows = Array.from(body.rows);
    rows.sort((a, b) => {
      const first = a.cells[column].dataset.value ?? a.cells[column].textContent.trim();
      const second = b.cells[column].dataset.value ?? b.cells[column].textContent.trim();
      const order = numeric ? Number(first) - Number(second) : first.localeCompare(second, 'ja');
      return descending ? -order : order;
    });
    table.querySelectorAll('th[aria-sort]').forEach(cell => cell.removeAttribute('aria-sort'));
    heading.setAttribute('aria-sort', descending ? 'descending' : 'ascending');
    body.append(...rows);
  });
});
"""


def fmt(value):
    return f"{value:,}"


def pct(value):
    return "—" if value is None else f"{value:.1%}"


def text(value):
    return escape(str(value), quote=True)


def metric(label, value, detail):
    return f'<div class="metric"><span>{text(label)}</span><strong>{text(value)}</strong><small>{text(detail)}</small></div>'


def explain(method, application):
    return f"""
    <div class="explainer">
      <div class="panel"><h3>どんな手法か</h3><p>{method}</p></div>
      <div class="panel"><h3>今回行ったこと</h3><p>{application}</p></div>
    </div>"""


def bar_list(items):
    maximum = max((count for _, count in items), default=1)
    return '<div class="bar-list">' + "".join(
        f'<div class="bar-row"><span>{text(name)}</span><span class="bar-bg" aria-hidden="true">'
        f'<span class="bar-fill" style="--fill:{count / maximum:.2%}"></span></span><span class="bar-number">{fmt(count)}</span></div>'
        for name, count in items
    ) + '</div>'


def table(headers, cells, *, css="", sort=None, default_sort=None):
    headings = []
    for index, name in enumerate(headers):
        aria = ' aria-sort="descending"' if index == default_sort else ''
        if sort:
            name = f'<button type="button" data-sort="{sort[index]}">{text(name)}</button>'
        else:
            name = text(name)
        headings.append(f'<th scope="col"{aria}>{name}</th>')
    body = "".join(f'<tr>{"".join(row)}</tr>' for row in cells)
    return f'<div class="scroller"><table class="{css}"><thead><tr>{"".join(headings)}</tr></thead><tbody>{body}</tbody></table></div>'


def td(value):
    return f'<td>{text(value)}</td>'


def num(value, label):
    return f'<td class="number" data-value="{value}">{text(label)}</td>'


def similarity_cell(value):
    return (f'<td class="number similarity" data-value="{value}">'
            f'<meter min="0" max="1" value="{value}" aria-hidden="true"></meter>{value:.3f}</td>')


def clustering_scores(reports, drugs):
    return [
        (label, result['score'])
        for label, result in [('報告', reports), ('薬剤', drugs)]
        if result.get('score') is not None
    ]


def overview_summary_html(n, tree, pairs, reports, drugs):
    sentences = []
    drug_event_pairs = pairs['tables'][0]
    if drug_event_pairs:
        drug, event, count, _, _, _, lift = drug_event_pairs[0]
        expected = f'それぞれの報告頻度から見込まれる約{count / lift:.2f}件'
        finding = f'{expected}を上回り、詳しく確認する候補になりました。' if lift > 1 else f'共報告の見込みは、{expected}でした。'
        sentences.append(
            f'シロドシンが被疑薬とされた{fmt(n)}報告のうち、{text(drug)}と{text(event)}が一緒に記録されたのは'
            f'<strong>{fmt(count)}件</strong>でした。{finding}'
        )

    auc = tree.get('auc')
    if auc is not None:
        if abs(auc - .5) < AUC_NEAR_CHANCE_MARGIN:
            sentences.append('決定木では、患者背景から転帰不良を見分ける力が弱い結果でした。')
        else:
            sentences.append(f'決定木の検証では、転帰不良を見分ける力を表すROC AUCが{auc:.3f}でした。')

    scores = clustering_scores(reports, drugs)
    if scores:
        if all(abs(score) < SILHOUETTE_NEAR_ZERO_MARGIN for _, score in scores):
            sentences.append('クラスタリングでは群の境界が曖昧でした。')
        else:
            values = '、'.join(f'{label}が{score:.3f}' for label, score in scores)
            sentences.append(f'クラスタリングでは、群のまとまりを表すシルエット係数は{values}でした。')
    if drugs.get('neighbors'):
        sentences.append('似た薬剤を探す際は、個々の薬剤の有害事象報告パターンの類似度が参考になります。')

    if not sentences:
        return ''
    return f"""
      <div class="reading">
        <h3>分析結果のまとめ</h3>
        <p>{''.join(sentences)}</p>
      </div>"""


def overview_html(data, summary):
    n = data['n']
    counts = data['outcomes']
    known = counts[0] + counts[1]
    period = "〜".join(data['period']) + "年度" if data['period'] else "年度不明"
    metrics = "".join([
        metric("被疑薬報告", fmt(n) + "件", period),
        metric("転帰不良の報告割合", pct(counts[1] / known) if known else "—", f"判定可能な{fmt(known)}件中 {fmt(counts[1])}件"),
        metric("転帰判定不能", fmt(counts[None]) + "件", f"被疑薬報告全体の{pct(counts[None] / n)}"),
        metric("他の薬剤名を含む報告", fmt(data['named_drugs']) + "件", f"被疑薬報告全体の{pct(data['named_drugs'] / n)}"),
    ])
    roles = "、".join(f'{role} {fmt(count)}件' for role, count in data['roles'])
    sex = "、".join(f'{label} {fmt(count)}件' for label, count in data['sex'].most_common())
    raw = table(["有害事象行に記録された転帰", "行数"], [[td(label), td(fmt(count))] for label, count in data['raw_outcomes'].most_common()])
    age = table(["年齢", "報告件数"], [[td(label), td(fmt(count))] for label, count in data['age'].most_common()])
    return f"""
    <section id="overview" data-page aria-labelledby="overview-title">
      <h2 id="overview-title" tabindex="-1">対象報告の概要</h2>
      <p>JADERは、医薬品の副作用が疑われた報告を集めたデータベースです。{text(data['dataset'])}に含まれる全{fmt(data['total'])}報告から、シロドシンが被疑薬として記録された報告を抽出しました。</p>
      <p class="caption">被疑薬は、報告時に関係が疑われた薬です。有害事象は、報告に記録された症状や検査値の異常などを指します。転帰は、その後に回復したかなどの経過です。</p>
      <div class="metric-grid">{metrics}</div>
      <p>少なくとも1つの有害事象が死亡、未回復、後遺症ありの場合を報告単位の転帰不良としました。
      全事象が回復または軽快の場合は回復・軽快のみの{fmt(counts[0])}件に分類しました。
      残りを判定不能とし、割合の分母から除きました。</p>
      <h3>分析ページ</h3>
      <div class="method-links">
        <a href="#tree"><strong>決定木</strong><span>転帰不良の報告割合が高かった患者背景の組み合わせは何か</span></a>
        <a href="#association"><strong>アソシエーション分析</strong><span>一緒に報告されやすい薬剤や有害事象は何か</span></a>
        <a href="#clusters"><strong>クラスタリング</strong><span>似た報告や似た報告パターンの薬剤はあるか</span></a>
      </div>
      <div class="two-col">
        <div class="panel"><h3>多く報告された有害事象</h3>{bar_list(data['top_events'])}</div>
        <div class="panel"><h3>一緒に報告された他の薬剤</h3>{bar_list(data['top_drugs'])}</div>
      </div>
      <p class="caption">各項目は同一報告内で1件。報告に複数の項目が含まれるため、項目別件数は重複します。</p>
      <details><summary>対象範囲と欠測の内訳</summary>
        <p>シロドシンの関与区分別の報告数は{text(roles)}です。複数の関与区分を含む報告は各区分に数えています。
        被疑薬報告のうち、有害事象名があるのは{fmt(data['named_events'])}件、原疾患等の記載があるのは{fmt(data['history'])}件でした。性別は{text(sex)}でした。</p>
        <div class="two-col">{age}{raw}</div>
        <p class="caption">有害事象行の内訳は、同じ報告に記録された複数の有害事象を含みます。</p>
      </details>
      {summary}
    </section>"""


def show_stat(stat):
    if stat['n'] == 0:
        return '0件'
    return f"{fmt(stat['poor'])}/{fmt(stat['n'])}件（{pct(stat['rate'])}）"


def stat_cell(stat):
    if stat['interval'] is None:
        return td('0件')
    low, high = stat['interval']
    return f'<td><span class="cell-main">{show_stat(stat)}</span><span class="cell-note">95%区間 {pct(low)}〜{pct(high)}</span></td>'


def node_html(node, answer=""):
    leaf = 'number' in node
    branch = f'<span class="tree-branch">{text(answer)}</span>' if answer else ''
    if leaf:
        heading = f"葉 {node['number']}"
        next_split = ''
    else:
        heading = '' if answer else '全対象の集計'
        yes = node_html(node['yes'], 'はい')
        no = node_html(node['no'], 'いいえ')
        next_split = f'<span class="tree-condition">{text(node["split"])}</span><ul>{yes}{no}</ul>'
    title = f'<strong>{text(heading)}</strong>' if heading else ''
    return (
        f'<li>{branch}<div class="tree-node{" leaf" if leaf else ""}">{title}'
        f'<span>学習 {show_stat(node["train"])}</span><span>検証 {show_stat(node["test"])}</span></div>'
        f'{next_split}</li>'
    )


def tree_reading(result):
    top = result['leaves'][0]
    train, test = top['train'], top['test']
    baseline = result['root']['test']
    conditions = []
    for item, is_present in top['path']:
        category, _, name = item.partition('：')
        if category == '原疾患等':
            condition = f'{name}の記録{"あり" if is_present else "なし"}'
        else:
            condition = f'{name}に{"該当" if is_present else "非該当"}'
        conditions.append(f'<li>{text(condition)}</li>')
    paths = (f'<p>分岐図の上から質問に答え、枝の終点にあるグループ（葉）まで進みます。'
             f'例えば、学習データで転帰不良の割合が最も高かった葉{top["number"]}には、次の条件をすべて満たす報告が入ります。</p>'
             f'<ul class="branch-steps">{"".join(conditions)}</ul>') if conditions else '<p>決定木は報告を枝分かれさせず、全体を1グループとしました。</p>'
    validation = '検証データには、このグループに入る報告がありませんでした。'
    if test['n']:
        validation = (
            f'別に取り分けた検証データでは、このグループに入った{fmt(test["n"])}件のうち、'
            f'<strong>{fmt(test["poor"])}件（{pct(test["rate"])}）</strong>が転帰不良でした。'
        )
    auc_note = '今回は0.50に近く、患者背景で転帰を見分ける力は弱い結果でした。' if abs(result['auc'] - .5) < AUC_NEAR_CHANCE_MARGIN else ''
    return f"""
      <div class="reading">
        <h3>結果の読み方</h3>
        {paths}
        <p>枝分かれの条件を作った学習データでは、このグループの<strong>{show_stat(train)}</strong>が転帰不良でした。
        {validation}検証データ全体では{show_stat(baseline)}でした。</p>
        <p>検証側の割合を学習側や検証データ全体と見比べると、別の報告でも同じ傾向がどの程度見られたかが分かります。
        検証側の件数が少ないと、転帰不良が1件増減するだけで割合が大きく変わります。「記録なし」には、実際に病気があったか分からない報告も含まれます。</p>
        <p>転帰不良の報告を、それ以外の報告より上位に並べられるかを表す指標（ROC AUC）は<strong>{result['auc']:.3f}</strong>でした。
        この指標は0.50が無作為の目安で、1に近いほど見分けやすくなります。{auc_note}
        バランス正解率は、転帰不良とそれ以外をそれぞれ正しく分類した割合の平均で、<strong>{pct(result['balanced'])}</strong>でした。
        今回の条件は、詳しく確認する報告を選ぶための仮説として使えます。</p>
      </div>"""


def tree_details(result):
    leaves = []
    for leaf in result['leaves']:
        path = ' → '.join(f'{item}（{"該当" if yes else "記録なし／非該当"}）' for item, yes in leaf['path'])
        leaves.append([td(leaf['number']), td(path or '全対象'), stat_cell(leaf['train']), stat_cell(leaf['test'])])
    leaf_table = table(['葉', '患者背景の組み合わせ', '学習データ', '検証データ'], leaves, css='leaf-table')
    return f"""
    <details open>
      <summary>決定木の分岐図・グループ別の集計</summary>
      <p>転帰の比率を保って分割し、学習データで極端に少ない背景を除いた{result['features']}項目を分岐の候補にしました。</p>
      <p class="scoreline">検証 ROC AUC <strong>{result['auc']:.3f}</strong>　バランス正解率 <strong>{pct(result['balanced'])}</strong></p>
      <p class="caption" id="tree-guide">枠内の件数と割合は、その枠まで進んだ報告の集計です。枠の下にある条件に答え、左の「はい」または右の「いいえ」に進みます。</p>
      <div class="tree" role="region" aria-label="決定木の分岐図" aria-describedby="tree-guide" tabindex="0"><ul class="tree-root">{node_html(result['root'])}</ul></div>
      <h3>葉ごとの転帰不良割合</h3>
      {leaf_table}
      <p class="caption">学習データでの割合が高い順。各葉の学習用報告は最低{result['minimum']}件、最大深さは3です。
      区間はWilson法で算出しました。背景の記録なしには、該当するか分からない報告も含まれます。
      検証側の件数と幅を確認してください。分岐はデータから探索したため、各区間に探索の影響は含まれません。</p>
    </details>"""


def tree_html(result, overview):
    outcomes = overview['outcomes']
    known = outcomes[0] + outcomes[1]
    explanation = explain(
        '報告を「80歳代か」「ある原疾患の記録があるか」といった質問で枝分かれさせる手法です。'
        '転帰不良の割合に差が出る質問をデータから選び、最後にできたグループごとに件数と割合を比べます。',
        f'シロドシンが被疑薬の報告から、転帰が判定できた{fmt(known)}件を対象にしました。'
        f'およそ7割で年齢・性別・原疾患等の組み合わせを探し、残りの約3割で同じ組み合わせの割合を確かめました。'
        f'転帰不良は死亡・未回復・後遺症ありのいずれかが記録された報告です。判定不能の{fmt(outcomes[None])}件は対象外です。',
    )
    findings = f'<p>{text(result["error"])}</p>' if 'error' in result else tree_reading(result) + tree_details(result)
    return f"""
    <section id="tree" data-page aria-labelledby="tree-title">
      <h2 id="tree-title" tabindex="-1">決定木</h2>
      <p class="lead">どのような患者背景の組み合わせで、転帰不良の報告割合が高かったか</p>
      {explanation}
      {findings}
    </section>"""


def pair_table(rules, left_counts, right_counts):
    if not rules:
        return "<p>共報告が最低件数に達する組み合わせはありませんでした。</p>"
    cells = [
        [
            td(a), td(b), num(left_counts[a], fmt(left_counts[a])), num(right_counts[b], fmt(right_counts[b])),
            num(count, fmt(count)), num(support, pct(support)), num(ab, pct(ab)), num(ba, pct(ba)), num(lift, f'{lift:.2f}'),
        ]
        for a, b, count, support, ab, ba, lift in rules
    ]
    headers = ['項目A', '項目B', '報告件数 A', '報告件数 B', '共報告件数', '支持度', '確信度 A→B', '確信度 B→A', 'リフト']
    return table(headers, cells, css='pair-table', sort=['text', 'text'] + ['number'] * (len(headers) - 2), default_sort=4)


def heatmap_html(matrix, headers, drug_counts, event_counts):
    if not matrix or not headers:
        return ""
    head = '<th scope="col">他の薬剤</th>' + "".join(
        f'<th scope="col">{text(name)}<span class="cell-note">（{fmt(event_counts[name])}件）</span></th>' for name in headers
    )
    maximum = max(1, max(cell[2] for row in matrix for cell in row))
    rows = []
    for row in matrix:
        items = []
        for a, b, count, support, ab, ba, lift in row:
            description = f'{a} × {b}　{count}件　支持度 {pct(support)}　リフト {lift:.2f}'
            tone = 98 - 43 * count / maximum
            items.append(f'<td style="--tone:{tone:.1f}%" title="{text(description)}">{fmt(count)}</td>')
        drug = row[0][0]
        rows.append(f'<tr><th scope="row">{text(drug)}<span class="cell-note">（{fmt(drug_counts[drug])}件）</span></th>{"".join(items)}</tr>')
    return f'<div class="scroller"><table class="heatmap"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def association_reading(result, n):
    if not result['tables'][0]:
        return f'<p>他の薬剤と有害事象の組み合わせで、共報告が{result["minimum"]}件に達したものはありませんでした。</p>'
    drug, event, count, support, confidence, reverse_confidence, lift = result['tables'][0][0]
    drug_count, event_count = result['drug_counts'][drug], result['event_counts'][event]
    expected = drug_count * event_count / n
    metrics = "".join([
        metric('実際の共報告', f'{fmt(count)}件', f'全{fmt(n)}報告の{pct(support)}（支持度）'),
        metric('それぞれの頻度から見込まれる共報告', f'約{expected:.2f}件', f'{fmt(drug_count)}件 × {fmt(event_count)}件 ÷ {fmt(n)}件'),
        metric('実際と見込みの比（リフト）', f'{lift:.2f}倍', '1倍は見込まれる件数と同程度'),
    ])
    return f"""
      <div class="reading">
        <h3>結果の読み方</h3>
        <p>他の薬剤と有害事象の共報告で件数が最も多い組み合わせから、<strong>{text(drug)}と{text(event)}</strong>を見ます。
        {text(drug)}は{fmt(drug_count)}報告、{text(event)}は{fmt(event_count)}報告に記録され、同じ報告に両方あったのは{fmt(count)}件でした。</p>
        <div class="metric-grid">{metrics}</div>
        <p>表の「確信度 A→B」は、この薬剤の記録がある{fmt(drug_count)}件のうち、{text(event)}も記録された{fmt(count)}件の割合で、<strong>{pct(confidence)}</strong>です。
        逆向きの「確信度 B→A」は、{text(event)}の記録がある{fmt(event_count)}件のうち、この薬剤も記録された{fmt(count)}件の割合で、<strong>{pct(reverse_confidence)}</strong>です。
        同じ共報告件数でも、どちらの項目を基準にするかで分母が変わります。</p>
        <p>リフトは、薬剤と事象の記録が互いに関係なく現れると仮定したときの見込みに対して、実際に何倍一緒に報告されたかを表します。
        1より大きければ見込みより多く、1より小さければ見込みより少なかったという意味です。
        見込まれる件数が小さいと、共報告が数件でもリフトが大きくなるため、実際の件数と合わせて読みます。</p>
        <p>この組み合わせは、併用薬や元の病気、報告の経緯を詳しく確認する候補になります。服用者全体での発生率や薬剤との因果関係を評価するには、服用者数や治療経過などの情報が必要です。</p>
      </div>"""


def associations_html(result, n):
    drug_counts = result['drug_counts']
    event_counts = result['event_counts']
    groups = (
        ('他の薬剤と有害事象', drug_counts, event_counts),
        ('他の薬剤同士', drug_counts, drug_counts),
        ('有害事象同士', event_counts, event_counts),
    )
    blocks = []
    for index, (name, left_counts, right_counts) in enumerate(groups):
        rules = result['tables'][index]
        state = ' open' if index == 0 else ''
        blocks.append(f'<details{state}><summary>{name}（{fmt(len(rules))}組）</summary>{pair_table(rules, left_counts, right_counts)}</details>')
    description = explain(
        '同じ報告に一緒に出てくる項目の組み合わせを探す手法です。'
        'もともと報告の多い項目は偶然でも一緒に出やすいため、実際の共報告件数を、それぞれの報告頻度から見込まれる件数と比べます。',
        f'シロドシンが被疑薬とされた全{fmt(n)}報告で、他の薬剤と有害事象、薬剤同士、有害事象同士の3種類を集計しました。'
        f'表では同じ報告に両方が記録された件数が{result["minimum"]}件以上の組み合わせを掲載しました。'
        '他の薬剤には、被疑薬・併用薬・相互作用として記録された薬剤を含みます。',
    )
    return f"""
    <section id="association" data-page aria-labelledby="association-title">
      <h2 id="association-title" tabindex="-1">アソシエーション分析</h2>
      <p class="lead">どの薬剤や有害事象が一緒に報告されやすいか</p>
      {description}
      {association_reading(result, n)}
      <details open>
      <summary>共報告のヒートマップ・組み合わせ一覧</summary>
      <h3>頻出する薬剤と有害事象の共報告件数</h3>
      {heatmap_html(result['heat'], result['events'], drug_counts, event_counts)}
      <p class="caption">行と列には、それぞれ報告件数の多い上位8項目を表示しています。見出しの括弧内はその項目の報告件数、マスの数字と色の濃さは共報告件数を表します。</p>
      <h3>共報告が{result['minimum']}件以上の組み合わせ</h3>
      <p>「報告件数 A」「報告件数 B」は各項目を含む報告数です。「共報告件数」は両方を含む報告数です。
      支持度は全報告に占める共報告の割合、確信度A→BはAのある報告にBもある割合です。
      リフトは共報告件数を、AとBの報告が独立と仮定した場合の期待件数で割った値です。列見出しを押すと並べ替えられます。</p>
      {''.join(blocks)}
      <p class="caption">共報告には年齢、適応、他の薬剤、報告のきっかけなどが影響します。リフトは探索用の記述指標です。</p>
      </details>
    </section>"""


def candidate_details(result):
    if not result.get('candidates'):
        return ''
    candidates = [[td(k), td(fmt(n)), td(f'{score:.3f}' if score is not None else '最低件数未満')] for k, n, score in result['candidates']]
    return '<details><summary>グループ数ごとの評価</summary>' + table(['グループ数', '最小グループの大きさ', 'シルエット係数'], candidates) + '</details>'


def with_counts(items, n):
    if not items:
        return '記録なし'
    return '、'.join(f'{text(name)} {fmt(count)}件（{pct(count / n)}）' for name, count in items)


def report_clusters_html(result, n):
    if 'error' in result:
        detail = f'<p>{text(result["error"])}</p>'
        return detail + candidate_details(result)
    cards = []
    for group in result['groups']:
        size = group['n']
        cards.append(f"""
        <div class="panel"><h4>グループ{group['id']}　{fmt(size)}件</h4>
        <dl><dt>主な有害事象</dt><dd>{with_counts(group['events'], size)}</dd>
        <dt>主な年齢層</dt><dd>{with_counts(group['age'], size)}</dd>
        <dt>主な原疾患等</dt><dd>{with_counts(group['history'], size)}</dd></dl></div>""")
    return f"""
      <p>{fmt(result['terms'])}種類の有害事象を使い、対象は{fmt(n)}件中{fmt(result['n'])}件でした。
      有害事象ごとに4報告以上を要し、その条件を満たす事象がない{fmt(n - result['n'])}報告を分類から除きました。
      有害事象と患者背景のJaccard距離を7対3で混合し、群平均法で分類しました。</p>
      <p class="scoreline"><strong>{len(result['groups'])}群</strong>　シルエット係数 <strong>{result['score']:.3f}</strong></p>
      <div class="group-grid">{''.join(cards)}</div>
      {candidate_details(result)}"""


def drug_clusters_html(result):
    if 'error' in result:
        return f'<p>{text(result["error"])}</p>'
    neighbors = table(
        ['薬剤', '有害事象名ありの被疑薬報告', 'シロドシンとの類似度', 'グループ', '類似度への寄与が大きい共通事象'],
        [[td(name), num(n, fmt(n)), similarity_cell(value), td(label or '—'), td('、'.join(terms))]
         for name, n, value, label, terms in result['neighbors']],
        css='leaf-table', sort=['text', 'number', 'number', 'number', 'text'], default_sort=2,
    )
    grouping = '<p>最小グループの大きさを満たす分割が得られなかったため、類似薬の順位を表示します。</p>'
    if result['groups']:
        cells = [[td(label), td(fmt(size)), td('、'.join(names))] for label, size, names in result['groups']]
        grouping = (
            f'<p class="scoreline"><strong>{len(result["groups"])}群</strong>　シロドシンはグループ{result["target_group"]}　'
            f'シルエット係数 <strong>{result["score"]:.3f}</strong></p>'
            '<details><summary>全グループの大きさと代表薬</summary>'
            + table(['グループ', '薬剤数', '被疑薬報告件数が多い薬剤'], cells) + '</details>'
        )
    return f"""
      <p>有害事象名を含む被疑薬報告が{result['minimum_reports']}件以上の薬剤とシロドシンを対象としました。
      全{fmt(result['n'])}剤の{fmt(result['terms'])}事象について、薬剤ごとの報告割合の並びをコサイン類似度で比較し、
      各薬剤の報告割合ベクトルを単位長にそろえてK-meansで分類しました。
      群の評価にはコサイン距離を用いました。
      共通事象欄は2剤での報告割合の積が大きい順です。</p>
      {grouping}
      <h3>シロドシンに報告パターンが近い薬剤</h3>
      {neighbors}
      <p class="caption">類似度は1に近いほど有害事象の報告パターンが似ています。被疑薬が複数ある報告は該当薬剤それぞれの集計に含めています。患者背景や適応の違いは調整していません。</p>
      {candidate_details(result)}"""


def cluster_score_reading(reports, drugs):
    scores = clustering_scores(reports, drugs)
    if not scores:
        return ''

    values = '、'.join(f'{label}が<strong>{score:.3f}</strong>' for label, score in scores)
    interpretation = ''
    if all(abs(score) < SILHOUETTE_NEAR_ZERO_MARGIN for _, score in scores):
        interpretation = '今回の値は0に近く、分けた群を明確に異なるタイプとみなす根拠は弱い結果です。'

    comparisons = []
    report_candidates = reports.get('candidates', [])
    if len(report_candidates) > 1 and sum(score is not None for _, _, score in report_candidates) == 1:
        comparisons.append(
            f'報告では、候補の中で1群あたり最低{reports["minimum"]}件という条件を満たしたのは'
            f'{len(reports["groups"])}群だけでした。'
        )
    drug_candidates = sorted(
        ((k, score) for k, _, score in drugs.get('candidates', []) if score is not None),
        key=lambda candidate: candidate[1], reverse=True,
    )
    if len(drug_candidates) >= 2:
        (best_k, best_score), (next_k, next_score) = drug_candidates[:2]
        displayed_difference = round(best_score, 3) - round(next_score, 3)
        comparisons.append(
            f'薬剤では、採用した{best_k}群は{best_score:.3f}、次に高かった{next_k}群は{next_score:.3f}で、'
            f'表示値の差は<strong>{displayed_difference:.3f}</strong>でした。'
        )
    comparison = f'<p>{"".join(comparisons)}</p>' if comparisons else ''
    return f"""
        <p>群全体のまとまりを測るシルエット係数は{values}でした。各報告や薬剤について、自分の群と最も近い別の群のどちらに近いかを比べ、全体で平均した指標です。
        1に近いほど群がはっきり分かれ、0に近いほど境界が曖昧です。0.5を目安にする場合も、どの程度の分離が必要かは分類の使い道によって変わります。{interpretation}</p>
        {comparison}"""


def clustering_reading(reports, drugs):
    if 'error' in reports:
        report_summary = text(reports['error'])
    else:
        descriptions = []
        for group in reports['groups'][:2]:
            n = group['n']
            descriptions.append(f'{fmt(n)}件の群では{with_counts(group["events"][:2], n)}などが記録されました。')
        report_summary = f'{fmt(reports["n"])}件を<strong>{len(reports["groups"])}群</strong>にまとめました。' + ''.join(descriptions)

    if 'error' in drugs:
        drug_summary = text(drugs['error'])
    else:
        drug_summary = f'{fmt(drugs["n"])}剤を<strong>{len(drugs["groups"])}群</strong>にまとめました。' if drugs['groups'] else f'{fmt(drugs["n"])}剤の報告パターンを比較しました。'
        neighbors = '、'.join(f'<strong>{text(name)}</strong>（類似度 {similarity:.3f}）' for name, _, similarity, _, _ in drugs['neighbors'][:2])
        drug_summary += f'シロドシンに報告パターンが最も近い2剤は{neighbors}でした。'
        if all(label == drugs['target_group'] for _, _, _, label, _ in drugs['neighbors'][:2]) and drugs['groups']:
            drug_summary += 'この2剤はシロドシンと同じ群に入りました。'
        drug_summary += (
            '似た報告パターンを探すときは、一覧の「シロドシンとの類似度」で2剤の近さを確認し、'
            '「類似度への寄与が大きい共通事象」で、どの有害事象の報告が類似度に影響したかを見ます。'
        )
    return f"""
      <div class="reading">
        <h3>結果の読み方</h3>
        <div class="two-col">
          <div><h4>報告のグループ</h4><p>{report_summary}</p></div>
          <div><h4>薬剤のグループと類似薬</h4><p>{drug_summary}</p></div>
        </div>
        {cluster_score_reading(reports, drugs)}
        <p>詳しく読む報告や比較候補の薬剤を絞る手がかりになります。薬剤間で実際の副作用の頻度を比べるには、薬剤ごとの服用者数を把握し、患者背景などの違いを考慮した分析が必要です。</p>
      </div>"""


def clustering_html(reports, drugs, n):
    description = explain(
        'あらかじめグループ名や正解を与えず、共通する特徴が多いものをまとめる手法です。'
        '何を「似ている」とみなすかで、できるグループやその大きさが変わります。',
        f'<strong>報告の分類</strong>では、全{fmt(n)}報告のうち、4件以上に現れる事象を含む報告を対象に、'
        '報告された有害事象と患者背景が似た報告をまとめました。<br>'
        '<strong>薬剤の分類</strong>では、薬剤ごとに有害事象の報告割合の並びを作り、'
        'そのパターンが似た薬剤をまとめました。',
    )
    return f"""
    <section id="clusters" data-page aria-labelledby="clusters-title">
      <h2 id="clusters-title" tabindex="-1">クラスタリング</h2>
      <p class="lead">似た特徴を持つ報告や、似た報告パターンの薬剤はあるか</p>
      {description}
      {clustering_reading(reports, drugs)}
      <details open>
        <summary>報告グループの内訳・類似薬の一覧</summary>
        <p>2〜6群から、各群の最小サイズ（報告8件、薬剤5剤）を満たす分割のうち平均シルエット係数が最大のものを採用しました。</p>
        <h3>シロドシンの報告を分類</h3>
        {report_clusters_html(reports, n)}
        <h3>薬剤を有害事象の報告パターンで分類</h3>
        {drug_clusters_html(drugs)}
      </details>
    </section>"""


def write_report(path, overview, tree, pairs, report_clusters, drug_clusters):
    summary = overview_summary_html(overview['n'], tree, pairs, report_clusters, drug_clusters)
    content = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>シロドシンの副作用報告分析 | JADER</title><style>{STYLES}</style></head><body>
<a class="skip" href="#main">本文へ移動</a>
<header><div class="wrap"><p>PMDA 医薬品副作用データベース（JADER）</p><h1>シロドシンの副作用報告分析</h1>
<p>患者背景と転帰、共報告の組み合わせ、報告パターンの類似性</p></div></header>
<nav aria-label="分析ページ"><div class="wrap"><a href="#overview">概要</a><a href="#tree">決定木</a><a href="#association">アソシエーション分析</a>
<a href="#clusters">クラスタリング</a><a href="#methods">方法と出典</a></div></nav>
<main id="main" class="wrap">
{overview_html(overview, summary)}
{tree_html(tree, overview)}
{associations_html(pairs, overview['n'])}
{clustering_html(report_clusters, drug_clusters, overview['n'])}
<section id="methods" data-page aria-labelledby="methods-title">
  <h2 id="methods-title" tabindex="-1">集計方法と出典</h2>
  <ul>
    <li>症例一覧・医薬品・副作用・原疾患等の4表を識別番号と報告回数で照合し、識別番号ごとに公開データにある最大の報告回数を採用しました。</li>
    <li>医薬品の一般名はNFKCで正規化し、シロドシンは完全一致で抽出しました。有害事象と原疾患等も同様に正規化しました。</li>
    <li>CSVの転帰は有害事象ごとの記録です。このレポートでは1報告の中に転帰不良が1つでもあれば転帰不良とし、回復・軽快と不明が混在する報告は判定不能としました。</li>
    <li>決定木の特徴量に転帰や有害事象を入れず、報告のクラスタリングでも転帰欄は特徴に使っていません。薬剤と事象の対応は報告単位です。</li>
  </ul>
  <p class="callout">掲載割合は報告内の割合です。服用者全体の発生率や薬剤との因果関係は推定できません。同一症例が別の識別番号で報告されることもあります。</p>
  <p>出典は独立行政法人医薬品医療機器総合機構（PMDA）の医薬品副作用データベース（Japanese Adverse Drug Event Report database、JADER）です。
  <a href="https://www.pmda.go.jp/safety/info-services/drugs/adr-info/suspected-adr/0004.html">データセットの項目と注意事項</a> ·
  <a href="https://www.pmda.go.jp/safety/info-services/drugs/adr-info/suspected-adr/0003.html">JADER利用規約</a></p>
</section></main><script>{SCRIPT}</script></body></html>"""
    content = "\n".join(line.rstrip(" \t") for line in content.split("\n"))
    temporary = NamedTemporaryFile(dir=path.parent, suffix=".html.tmp", delete=False)
    temporary_path = Path(temporary.name)
    try:
        with temporary:
            temporary.write(content.encode("utf-8"))
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)
