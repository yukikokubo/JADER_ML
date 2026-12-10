"""Generate the standalone JADER report with Python 3.10 or later."""

import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import combinations
from math import ceil, sqrt
from pathlib import Path
from sys import intern
from unicodedata import normalize

import numpy as np
from scipy.spatial.distance import pdist, squareform
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.feature_extraction import DictVectorizer
from sklearn.metrics import balanced_accuracy_score, roc_auc_score, silhouette_score
from sklearn.metrics.pairwise import cosine_distances
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import normalize as unit_normalize
from sklearn.tree import DecisionTreeClassifier

from silodosin_html import write_report


TARGET = "シロドシン"
SUSPECT = "被疑薬"
ROLES = (SUSPECT, "併用薬", "相互作用")
POOR = {"死亡", "未回復", "後遺症あり"}
FAVORABLE = {"回復", "軽快"}
MISSING = {"", "不明", "-", "－", "未記入", "情報なし"}
SEED = 202611
PAIR_MIN = 5
DRUG_MIN = 100

VERSION_COLUMNS = ("識別番号", "報告回数")


@dataclass
class Report:
    sex: str = "不明"
    age: str = "不明"
    year: str = ""
    history: set[str] = field(default_factory=set)
    drugs: set[str] = field(default_factory=set)
    events: set[str] = field(default_factory=set)
    outcomes: set[str] = field(default_factory=set)

    @property
    def outcome(self):
        if self.outcomes & POOR:
            return 1
        if self.outcomes and self.outcomes <= FAVORABLE:
            return 0
        return None


def rows(data_dir, table, columns):
    paths = sorted(data_dir.glob(f"{table}[0-9][0-9][0-9][0-9][0-9][0-9]*.csv"))
    if not paths:
        raise FileNotFoundError(f"{data_dir} に {table} のCSVがありません")
    if len({path.stem[:len(table) + 6] for path in paths}) != 1:
        raise ValueError(f"{table} のCSVに複数の公開月が含まれています")
    for path in paths:
        with path.open(encoding="cp932", newline="") as source:
            reader = csv.reader(source, strict=True)
            header = next(reader)
            indexes = [header.index(name) for name in VERSION_COLUMNS + columns]
            for row in reader:
                if row:
                    try:
                        case, version, *values = (row[index] for index in indexes)
                        yield case, int(version), *values
                    except (IndexError, ValueError) as error:
                        raise ValueError(f"{path.name} {reader.line_num}行目の形式を確認してください") from error


@lru_cache(maxsize=16384)
def normalized(value):
    return intern(normalize("NFKC", value).strip())


def clean_outcome(value):
    name = normalized(value)
    if name in {"回復(後)", "回復(後遺症あり)"}:
        return "後遺症あり"
    if name in MISSING:
        return "不明"
    return name


def load_data(data_dir):
    latest = {}
    demo_columns = ("性別", "年齢", "報告年度・四半期")
    for case, version, *_ in rows(data_dir, "demo", demo_columns):
        latest[case] = max(version, latest.get(case, version))

    # The same drug may have several records in one report. Deduplicate by name.
    suspected = defaultdict(list)
    target_roles = defaultdict(set)
    drug_columns = ("医薬品の関与", "医薬品（一般名）")
    for case, version, role, raw_name in rows(data_dir, "drug", drug_columns):
        if latest.get(case) != version:
            continue
        name = normalized(raw_name)
        if name == TARGET:
            target_roles[role].add(case)
        if role == SUSPECT and name not in MISSING:
            suspected[case].append(name)

    reports = {}
    target_ids = target_roles[SUSPECT]
    if not target_ids:
        raise ValueError(f"対象データに{TARGET}の被疑薬報告がありません")
    for case, version, sex, age, period in rows(data_dir, "demo", demo_columns):
        if case in target_ids and version == latest[case]:
            reports[case] = Report(sex=normalized(sex) or "不明", age=normalized(age) or "不明", year=period[:4])

    for case, version, role, raw_name in rows(data_dir, "drug", drug_columns):
        if case in reports and version == latest[case] and role in ROLES:
            name = normalized(raw_name)
            if name not in MISSING and name != TARGET:
                reports[case].drugs.add(name)

    for case, version, raw_history in rows(data_dir, "hist", ("原疾患等",)):
        if case in reports and version == latest[case]:
            name = normalized(raw_history)
            if name not in MISSING:
                reports[case].history.add(name)

    # Keep only potential comparators so the event scan and profiles use less memory.
    suspect_counts = Counter(name for names in suspected.values() for name in set(names))
    eligible = {name for name, count in suspect_counts.items() if count >= DRUG_MIN} | {TARGET}
    members = {case: tuple(set(names) & eligible) for case, names in suspected.items()}
    members = {case: names for case, names in members.items() if names}
    del suspected
    case_events = defaultdict(list)
    raw_outcomes = Counter()
    for case, version, raw_event, raw_outcome in rows(data_dir, "reac", ("有害事象", "転帰")):
        if case not in members and case not in reports:
            continue
        if latest[case] != version:
            continue
        event = normalized(raw_event)
        if case in reports:
            outcome = clean_outcome(raw_outcome)
            reports[case].outcomes.add(outcome)
            raw_outcomes[outcome] += 1
            if event not in MISSING:
                reports[case].events.add(event)
        if case in members and event not in MISSING:
            case_events[case].append(event)

    event_counts = defaultdict(Counter)
    denominators = Counter()
    for case, events in case_events.items():
        distinct_events = set(events)
        for name in members[case]:
            denominators[name] += 1
            event_counts[name].update(distinct_events)

    return list(reports.values()), target_roles, event_counts, denominators, raw_outcomes, len(latest)


def ranked(counter):
    return sorted(counter, key=lambda item: (-counter[item], item))


def frequent(reports, attribute):
    return Counter(term for report in reports for term in getattr(report, attribute))


def background(reports, minimum):
    result = defaultdict(set)
    label_by_attribute = {"age": "年齢", "sex": "性別"}
    for attribute, label in label_by_attribute.items():
        for name, count in Counter(getattr(report, attribute) for report in reports).items():
            if minimum <= count <= len(reports) - minimum:
                result[attribute].add(f"{label}：{name}")
    for name, count in frequent(reports, "history").items():
        if minimum <= count <= len(reports) - minimum:
            result["history"].add(f"原疾患等：{name}")
    return result


def background_items(report, included):
    if f"年齢：{report.age}" in included["age"]:
        yield f"年齢：{report.age}"
    if f"性別：{report.sex}" in included["sex"]:
        yield f"性別：{report.sex}"
    for name in report.history:
        if f"原疾患等：{name}" in included["history"]:
            yield f"原疾患等：{name}"


def summary(outcomes):
    total = len(outcomes)
    if total == 0:
        return {"n": 0, "poor": 0, "rate": None, "interval": None}
    poor = int(sum(outcomes))
    rate = poor / total
    z = 1.959963984540054
    adjusted = 1 + z**2 / total
    mid = (rate + z**2 / (2 * total)) / adjusted
    radius = z * sqrt(rate * (1 - rate) / total + z**2 / (4 * total**2)) / adjusted
    return {"n": total, "poor": poor, "rate": rate, "interval": (max(0, mid - radius), min(1, mid + radius))}


def decision_tree(reports):
    known = [report for report in reports if report.outcome is not None]
    counts = Counter(report.outcome for report in known)
    if min(counts.get(0, 0), counts.get(1, 0)) < 10 or len(known) < 60:
        return {"error": "転帰判定可能な報告60件以上、かつ各転帰10件以上を要します。"}
    labels = np.array([report.outcome for report in known])
    train, test = train_test_split(np.arange(len(known)), test_size=0.30, stratify=labels, random_state=SEED)
    minimum = max(10, ceil(len(train) * .05))
    included = background([known[i] for i in train], minimum)
    if not any(included.values()):
        return {"error": "両側に最低件数を満たす患者背景がありません。"}
    features = [{item: 1 for item in background_items(report, included)} for report in known]
    vectorizer = DictVectorizer(sparse=False)
    x_train = vectorizer.fit_transform([features[i] for i in train])
    x_test = vectorizer.transform([features[i] for i in test])
    model = DecisionTreeClassifier(max_depth=3, min_samples_leaf=minimum, random_state=SEED)
    model.fit(x_train, labels[train])
    tree = model.tree_
    features = vectorizer.get_feature_names_out()
    train_paths = model.decision_path(x_train).toarray().astype(bool)
    test_paths = model.decision_path(x_test).toarray().astype(bool)
    leaves = []

    def build_node(node, path):
        data = {"train": summary(labels[train][train_paths[:, node]]), "test": summary(labels[test][test_paths[:, node]])}
        if tree.children_left[node] == tree.children_right[node]:
            data.update(number=len(leaves) + 1, path=path)
            leaves.append(data)
        else:
            split = features[tree.feature[node]]
            data.update(
                split=split,
                yes=build_node(tree.children_right[node], path + [(split, True)]),
                no=build_node(tree.children_left[node], path + [(split, False)]),
            )
        return data

    root = build_node(0, [])
    return {
        "root": root, "leaves": sorted(leaves, key=lambda leaf: -leaf["train"]["rate"]),
        "minimum": minimum, "features": len(features),
        "auc": roc_auc_score(labels[test], model.predict_proba(x_test)[:, 1]),
        "balanced": balanced_accuracy_score(labels[test], model.predict(x_test)),
    }


def associations(reports):
    drugs, events = frequent(reports, "drugs"), frequent(reports, "events")
    drug_event, drug_drug, event_event = Counter(), Counter(), Counter()
    for report in reports:
        drug_terms = sorted(name for name in report.drugs if drugs[name] >= PAIR_MIN)
        event_terms = sorted(name for name in report.events if events[name] >= PAIR_MIN)
        drug_event.update((drug, event) for drug in drug_terms for event in event_terms)
        drug_drug.update(combinations(drug_terms, 2))
        event_event.update(combinations(event_terms, 2))
    total = len(reports)

    def metrics(a, b, count, left, right):
        return (a, b, count, count / total, count / left[a], count / right[b], count * total / (left[a] * right[b]))

    def rules(pairs, left, right):
        return [metrics(a, b, pairs[a, b], left, right) for a, b in ranked(pairs) if pairs[a, b] >= PAIR_MIN]

    top_drugs = [name for name in ranked(drugs) if drugs[name] >= PAIR_MIN][:8]
    top_events = [name for name in ranked(events) if events[name] >= PAIR_MIN][:8]
    heat = [[metrics(a, b, drug_event[a, b], drugs, events) for b in top_events] for a in top_drugs]
    return {
        "tables": [rules(drug_event, drugs, events), rules(drug_drug, drugs, drugs), rules(event_event, events, events)],
        "heat": heat, "events": top_events, "minimum": PAIR_MIN,
        "drug_counts": drugs, "event_counts": events,
    }


def choose_clusters(distances, minimum, fit_labels):
    scores = []
    best = None
    for k in range(2, min(6, len(distances) // minimum, len(distances) - 1) + 1):
        labels = fit_labels(k)
        smallest = int(np.bincount(labels, minlength=k).min())
        if smallest < minimum:
            scores.append((k, smallest, None))
            continue
        score = float(silhouette_score(distances, labels, metric="precomputed"))
        scores.append((k, smallest, score))
        if best is None or score > best[1]:
            best = labels, score
    if best is None:
        return None, None, scores
    labels, score = best
    # Number clusters by size so the most common pattern appears first.
    sizes = Counter(labels)
    numbering = {label: index for index, label in enumerate(ranked(sizes), start=1)}
    return np.array([numbering[label] for label in labels]), score, scores


def report_clusters(reports):
    cases = [report for report in reports if report.events]
    event_frequency = frequent(cases, "events")
    event_terms = {name for name, count in event_frequency.items() if count >= 4}
    eligible_cases = [case for case in cases if case.events & event_terms]
    minimum = 8
    if len(eligible_cases) < minimum * 2:
        return {"error": "採用する有害事象を含む報告が少なく、分類できませんでした。"}
    included = background(eligible_cases, 10)
    event_matrix = DictVectorizer(sparse=False).fit_transform([
        {term: 1 for term in case.events & event_terms} for case in eligible_cases
    ]).astype(bool)
    event_distance = pdist(event_matrix, metric="jaccard")
    background_matrix = DictVectorizer(sparse=False).fit_transform([
        {term: 1 for term in background_items(case, included)} for case in eligible_cases
    ]).astype(bool)
    distances = event_distance
    if background_matrix.shape[1]:
        distances = .70 * event_distance + .30 * pdist(background_matrix, metric="jaccard")
    matrix = squareform(distances)

    def fit_labels(k):
        return AgglomerativeClustering(n_clusters=k, metric="precomputed", linkage="average").fit_predict(matrix)

    labels, score, candidates = choose_clusters(matrix, minimum, fit_labels)
    result = {"n": len(eligible_cases), "minimum": minimum, "candidates": candidates, "score": score, "terms": len(event_terms)}
    if labels is None:
        return result | {"error": "各群の最低件数を満たす分割が見つかりませんでした。"}

    groups = []
    for label in sorted(set(labels)):
        members = [case for case, assigned in zip(eligible_cases, labels) if assigned == label]
        age = Counter(case.age for case in members)
        events = frequent(members, "events")
        history = frequent(members, "history")
        groups.append({
            "id": int(label), "n": len(members), "age": [(name, age[name]) for name in ranked(age)[:3]],
            "events": [(name, events[name]) for name in ranked(events)[:4]],
            "history": [(name, history[name]) for name in ranked(history)[:4]],
        })
    return result | {"groups": groups}


def drug_clusters(profiles, denominators):
    names = sorted(name for name, count in denominators.items() if count >= DRUG_MIN or name == TARGET)
    if TARGET not in names or len(names) < 3:
        return {"error": "有害事象名を含む報告のある比較対象薬が不足しています。"}
    target_index = names.index(TARGET)
    matrix = DictVectorizer().fit_transform([
        {term: count / denominators[name] for term, count in profiles[name].items()} for name in names
    ])
    matrix = unit_normalize(matrix)
    distances = cosine_distances(matrix)

    def fit_labels(k):
        return KMeans(n_clusters=k, n_init=10, random_state=SEED).fit_predict(matrix)

    labels, score, candidates = choose_clusters(distances, 5, fit_labels)
    neighbors = sorted((i for i, name in enumerate(names) if name != TARGET), key=lambda i: (distances[target_index, i], names[i]))[:12]
    compare = []
    for i in neighbors:
        name = names[i]
        common = Counter({
            term: count * profiles[name][term]
            for term, count in profiles[TARGET].items() if profiles[name][term]
        })
        compare.append((name, denominators[name], 1 - distances[target_index, i], int(labels[i]) if labels is not None else None, ranked(common)[:3]))

    groups = []
    if labels is not None:
        for label in sorted(set(labels)):
            indexes = np.flatnonzero(labels == label)
            representatives = sorted(indexes, key=lambda i: (-denominators[names[i]], names[i]))[:4]
            groups.append((int(label), len(indexes), [names[i] for i in representatives]))

    return {
        "n": len(names), "minimum_reports": DRUG_MIN, "minimum": 5, "terms": matrix.shape[1],
        "score": score, "candidates": candidates, "groups": groups, "neighbors": compare,
        "target_group": int(labels[target_index]) if labels is not None else None,
    }


def main():
    parser = argparse.ArgumentParser(description="JADERのシロドシン報告を分析し、HTMLに出力します。")
    parser.add_argument("--data-dir", type=Path, default=Path("pmdacasereport202611"))
    parser.add_argument("--output", type=Path, default=Path("silodosin_jader_report.html"))
    args = parser.parse_args()
    print("JADERのCSVを照合・集計しています。", flush=True)
    reports, roles, profiles, denominators, raw_outcomes, total = load_data(args.data_dir)
    outcome_counts = Counter(report.outcome for report in reports)
    print(f"被疑薬報告 {len(reports):,}件。決定木・共報告・クラスタリングを計算しています。", flush=True)
    drugs = frequent(reports, "drugs")
    events = frequent(reports, "events")
    tree = decision_tree(reports)
    pairs = associations(reports)
    report_groups = report_clusters(reports)
    drug_groups = drug_clusters(profiles, denominators)
    years = sorted(report.year for report in reports if report.year.isdecimal())
    overview = {
        "n": len(reports), "dataset": args.data_dir.name, "total": total,
        "period": (years[0], years[-1]) if years else None,
        "roles": [(role, len(roles[role])) for role in ROLES],
        "outcomes": outcome_counts, "raw_outcomes": raw_outcomes, "named_events": sum(bool(r.events) for r in reports),
        "named_drugs": sum(bool(r.drugs) for r in reports), "sex": Counter(r.sex for r in reports),
        "age": Counter(r.age for r in reports), "history": sum(bool(r.history) for r in reports),
        "top_events": [(name, events[name]) for name in ranked(events)[:8]],
        "top_drugs": [(name, drugs[name]) for name in ranked(drugs)[:8]],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_report(args.output, overview, tree, pairs, report_groups, drug_groups)
    print(f"HTML: {args.output.resolve()}", flush=True)
    print(f"転帰不良 {outcome_counts[1]}件、回復・軽快のみ {outcome_counts[0]}件、判定不能 {outcome_counts[None]}件", flush=True)
    print(f"共報告ルール（薬剤×事象、薬剤同士、事象同士） {[len(table) for table in pairs['tables']]}", flush=True)
    if "root" in tree:
        first = tree["leaves"][0]
        print(f"学習データで最も割合が高い葉: {first['path']} / 学習 {first['train']['poor']}/{first['train']['n']} / 検証 {first['test']['poor']}/{first['test']['n']} / AUC {tree['auc']:.3f}")
    print(f"報告クラスタ {[(g['id'], g['n']) for g in report_groups.get('groups', [])]} / silhouette {report_groups.get('score')}")
    print(f"薬剤比較 {drug_groups.get('n')}剤 / silhouette {drug_groups.get('score')} / 最も類似 {drug_groups.get('neighbors', [])[:3]}")


if __name__ == "__main__":
    main()
