"""初版の設計書を照合する。対象はプロジェクトのテンプレートに沿ったMarkdown。"""
from collections import defaultdict
import json
from pathlib import Path
import re
import unittest
from xml.etree import ElementTree

from test_docs import add_heading, markdown_lines


DOCS = Path(__file__).resolve().parents[1] / "docs"
FEATURES = "feature"
QUALITY = "quality/features"
INDEX = "quality/test-design.md"
CASES = "ケースID 条件ID 前提 入力・操作 期待結果 確認方法"
MATRIX = "機能ID 機能詳細 品質仕様 画面 API番号 主なテーブル"
SCENARIOS = "総合ID 完成条件 前提 操作 期待結果 関連ケース 確認方法"
CASE_SECTIONS = {"UT": 5, "IT": 6, "E2E": 6, "MT": 8}
EMPTY = re.compile(r"未記入|(?:TODO|FIXME|TBD)\b", re.I)


def require(ok, where, message):
    if not ok:
        raise ValueError(f"{where} {message}")


def register(seen, key, where):
    require(key not in seen, where, f"{key} が重複しています")
    seen.add(key)


def rows(path, lines, columns):
    """見出しの一致した表だけを読み、壊れた行を読み飛ばさない。"""
    headers = columns.split()
    active = False
    separator = False
    for number, line in lines:
        line = line.strip()
        if not line.startswith("|"):
            active = False
            continue
        where = f"{path}:{number}"
        cells = [s.strip() for s in re.split(r"(?<!\\)\|", line[1:-1])]
        if not active:
            active = cells == headers
            separator = active
            continue
        require(line.endswith("|") and len(cells) == len(headers), where, "表の列数が不正です")
        if separator:
            require(all(re.fullmatch(r":?-{3,}:?", s) for s in cells), where, "表の区切り行が不正です")
            separator = False
            continue
        require(all(cells) and not EMPTY.search(line), where, "表に未記入の項目があります")
        yield where, cells


def sections(path, text, template, title):
    lines = list(markdown_lines(text))
    require(lines and lines[0][1] == "# " + title, path, f"表題を「{title}」にしてください")
    expected = [s for _, s in markdown_lines(template) if s.startswith("## ")]
    headings = [s for _, s in lines if s.startswith("## ")]
    require(expected and headings == expected, path, "必須の見出し・順序がテンプレートと異なります")
    parts = defaultdict(list)
    section = 0
    for number, line in lines:
        if line.startswith("## "):
            section += 1
        elif section:
            require(not EMPTY.search(line), f"{path}:{number}", "未記入の項目があります")
            parts[section].append((number, line))
    for i, heading in enumerate(expected, 1):
        require(any(s.strip() and not s.startswith("### ") for _, s in parts[i]),
                path, f"{heading} が空です")
    return parts


def requirements(text):
    path = "docs/requirements.md"
    lines = list(markdown_lines(text))
    names = {}
    for where, (fid, name, _) in rows(path, lines, "ID 機能 内容"):
        require(re.fullmatch(r"F-[0-9]{2}", fid), where, f"機能IDが不正です {fid}")
        require(fid not in names, where, f"{fid} が重複しています")
        names[fid] = name

    completed = set()
    in_scope = False
    for number, line in lines:
        if re.match(r"^#{1,3} ", line):
            in_scope = line.startswith("### 5.2 ")
        if in_scope and re.match(r"^- \[[ xX]\]", line):
            where = f"{path}:{number}"
            key = re.match(r"^- \[[ xX]\] \*\*(C-[0-9]{2})\*\* \S", line)
            require(key, where, "完成条件IDまたは本文がありません")
            register(completed, key[1], where)
    require(names and completed, path, "機能または完成条件がありません")
    return names, completed


def file_map(paths, folder):
    result = {}
    for path in sorted(paths):
        if path.parent != Path(folder):
            continue
        match = re.fullmatch(r"f-([0-9]{2})-[a-z0-9]+(?:-[a-z0-9]+)*\.md", path.name)
        require(match, path, "ファイル名は f-01-recipe-list.md の形式にしてください")
        fid = f"F-{match[1]}"
        require(fid not in result, path, f"{fid} のファイルが重複しています")
        result[fid] = path.name
    return result


def feature_cases(fid, design_path, design, quality_path, quality):
    conditions = set()
    for where, (key, _) in rows(design_path, design[6], "条件ID 受け入れ条件"):
        require(re.fullmatch(fid + r"-AC[0-9]{2}", key), where, f"条件IDが不正です {key}")
        register(conditions, key, where)
    require(conditions, design_path, "受け入れ条件の表がありません")

    cases, covered, kinds = {}, set(), set()
    for section, lines in quality.items():
        for where, (key, ac, *_) in rows(quality_path, lines, CASES):
            case = re.fullmatch(fid + r"-(UT|IT|E2E|MT)[0-9]{2}", key)
            require(case and CASE_SECTIONS[case[1]] == section, where,
                    f"ケースIDまたは記載する節が不正です {key}")
            require(key not in cases, where, f"{key} が重複しています")
            cases[key] = section
            kinds.add(case[1])
            require(ac in conditions, where, f"存在しない条件IDです {ac}")
            covered.add(ac)
    require(covered == conditions, quality_path, f"確認ケースがありません {sorted(conditions - covered)}")
    missing = CASE_SECTIONS.keys() - kinds
    require(not missing, quality_path, f"検査区分が不足しています {sorted(missing)}")
    return cases


def check_features(docs, names):
    paths = [Path(p) for p in docs]
    designs = file_map(paths, FEATURES)
    specs = file_map(paths, QUALITY)
    for folder, files in [(FEATURES, designs), (QUALITY, specs)]:
        diff = names.keys() ^ files.keys()
        require(not diff, f"docs/{folder}", f"要件と機能IDが一致しません {sorted(diff)}")
    template = docs["quality/feature-template.md"]
    anchors = set()
    headings = [s[3:] for _, s in markdown_lines(template) if s.startswith("## ")]
    targets = {i: add_heading(anchors, title) for i, title in enumerate(headings, 1)}
    cases = {}
    for fid, name in names.items():
        filename = designs[fid]
        dp, qp = f"{FEATURES}/{filename}", f"{QUALITY}/{filename}"
        require(specs[fid] == filename, qp, f"対応ファイル名が異なります {specs[fid]}")
        title = f"{fid} {name}"
        design = sections(dp, docs[dp], docs["feature-template.md"], title)
        quality = sections(qp, docs[qp], template, title + "の品質仕様")
        require(f"(../{qp})" in docs[dp] and f"(../../{dp})" in docs[qp],
                dp, f"{qp} との相互リンクがありません")
        for key, section in feature_cases(fid, dp, design, qp, quality).items():
            cases[key] = f"features/{filename}#{targets[section]}"
    return designs, cases


def check_index(docs, files, cases, completed):
    lines = list(markdown_lines(docs[INDEX]))
    features, screens, tables = set(), set(), set()
    api = defaultdict(set)
    endpoints = {}
    for where, (number, method, path, _, ids, _, _) in rows(
            "api.md", markdown_lines(docs["api.md"]), "No. メソッド パス 画面と操作 機能 成功 主なテーブル"):
        require(re.fullmatch(r"[0-9]{2}", number), where, f"API番号が不正です {number}")
        require(number not in endpoints, where, f"API番号 {number} が重複しています")
        endpoints[number] = f"[{number} {method} {path}]"
        for fid in ids.split("、"):
            require(fid in files, where, f"存在しない機能IDです {fid}")
            register(api[fid], number, where)
    for where, (fid, design, spec, screen, operations, data) in rows(INDEX, lines, MATRIX):
        register(features, fid, where)
        require(fid in files, where, f"索引に未知の機能があります {fid}")
        filename = files[fid]
        require(design.endswith(f"](../feature/{filename})") and spec.endswith(f"](features/{filename})"),
                where, f"{fid} の索引リンクが異なります")
        require(sorted(operations.split("、")) == sorted(api[fid]), where, f"{fid} のAPI番号が操作一覧と異なります")
        for folder in (FEATURES, QUALITY):
            path = f"{folder}/{filename}"
            for number in sorted(api[fid]):
                require(endpoints[number] in docs[path], path, f"APIの記載を確認してください {endpoints[number]}")
        screens.update(screen.split("、"))
        tables.update(cell.strip("`") for cell in data.split("、"))
    require(features == files.keys(), INDEX, f"索引に機能がありません {sorted(files.keys() - features)}")
    expected_screens = set(re.findall(r"^### 4\.(\d+) ", docs["ui-ux.md"], re.M))
    expected_tables = set(re.findall(r"^### (\w+) — ", docs["database.md"], re.M))
    require(screens == expected_screens, INDEX, f"画面番号の不一致 {sorted(screens ^ expected_screens)}")
    require(tables == expected_tables, INDEX, f"テーブルの不一致 {sorted(tables ^ expected_tables)}")
    check_scenarios(lines, cases, completed)


def check_scenarios(lines, cases, completed):
    seen, covered = set(), set()
    for where, (key, cid, _, _, _, links, _) in rows(INDEX, lines, SCENARIOS):
        require(re.fullmatch(r"ST-[0-9]{2}", key), where, f"総合IDが不正です {key}")
        register(seen, key, where)
        require(cid in completed, where, f"存在しない完成条件です {cid}")
        covered.add(cid)
        for ref in links.split("、"):
            match = re.fullmatch(r"\[([^]]+)\]\(([^)]+)\)", ref)
            require(match and cases.get(match[1]) == match[2], where, f"関連ケースの参照が不正です {ref}")
    require(completed == covered, INDEX, f"総合テストがありません {sorted(completed - covered)}")


def check_json(text):
    def reject_constant(value):
        raise ValueError(f"api.md:{start} JSON例で使用できない値です {value}")

    start = None
    count = 0
    for line_no, line in enumerate(text.splitlines(), 1):
        if start is None:
            if match := re.fullmatch(r"(`{3,}|~{3,})\s*json", line.strip(), re.I):
                fence = match[1]
                start, body = line_no, []
        elif line.strip().startswith(fence) and not line.strip().strip(fence[0]):
            try:
                json.loads("\n".join(body), parse_constant=reject_constant)
            except json.JSONDecodeError as error:
                raise ValueError(f"api.md:{start + error.lineno} JSON例が不正です {error.msg}") from error
            count += 1
            start = None
        else:
            body.append(line)
    require(start is None, f"api.md:{start}", "JSON例が閉じていません")
    require(count, "api.md", "JSON例がありません")


def check_wireframes(ui, images):
    references = set(re.findall(r"\]\(wireframes/([^)]+\.svg)\)", ui))
    require(references and references == images.keys(), "ui-ux.md",
            f"ワイヤーフレームの参照が一致しません {sorted(references ^ images.keys())}")
    for name, data in images.items():
        try:
            root = ElementTree.fromstring(data)
        except ElementTree.ParseError as error:
            raise ValueError(f"wireframes/{name} SVGの構文エラー {error}") from error
        require(root.tag == "{http://www.w3.org/2000/svg}svg", name, "SVGのルート要素が不正です")
        ids = {e.get("id") for e in root.iter() if e.get("id")}
        for element in root.iter():
            for attr, value in element.attrib.items():
                refs = re.findall(r"url\(#([^)]+)\)", value)
                if attr in ("aria-labelledby", "aria-describedby"):
                    refs.extend(value.split())
                if attr.rsplit("}", 1)[-1] == "href" and value.startswith("#"):
                    refs.append(value[1:])
                for target in refs:
                    require(target in ids, name, f"SVGの参照先がありません #{target}")


class DesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = ["requirements.md", "api.md", "ui-ux.md", "database.md", INDEX,
                 "feature-template.md", "quality/feature-template.md"]
        for folder in (FEATURES, QUALITY):
            paths.extend(p.relative_to(DOCS).as_posix() for p in (DOCS / folder).glob("*.md"))
        cls.docs = {path: (DOCS / path).read_text(encoding="utf-8") for path in paths}

    def test_feature_pairs_and_coverage(self):
        names, completed = requirements(self.docs["requirements.md"])
        files, cases = check_features(self.docs, names)
        check_index(self.docs, files, cases, completed)

    def test_api_examples(self):
        check_json(self.docs["api.md"])

    def test_ui_wireframes(self):
        images = {p.name: p.read_bytes() for p in (DOCS / "wireframes").glob("*.svg")}
        check_wireframes(self.docs["ui-ux.md"], images)

    def test_missing_or_wrong_pair(self):
        names, _ = requirements(self.docs["requirements.md"])
        docs = self.docs.copy()
        key = next(p for p in docs if p.startswith(QUALITY + "/"))
        content = docs.pop(key)
        with self.assertRaisesRegex(ValueError, "機能ID"):
            check_features(docs, names)
        docs[key.replace(".md", "-other.md")] = content
        with self.assertRaisesRegex(ValueError, "ファイル名"):
            check_features(docs, names)

    def test_missing_section_or_placeholder(self):
        template = "## 1. 概要"
        for text in ["", template, template + "\n- 未記入"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                sections("example.md", "# 例\n" + text, template, "例")

    def test_requirement_ids(self):
        table = "| ID | 機能 | 内容 |\n| --- | --- | --- |\n| F-01 | 一覧 | 開く |\n"
        row = "- [ ] **C-01** 一覧を表示\n"
        for text, reason in [
            (table + "| F-01 | 一覧 | 別表示 |\n### 5.2 完成条件\n" + row, "重複"),
            (table + "### 5.2 完成条件\n" + row * 2, "重複"),
            (table + "### 5.2 完成条件\n- [ ] 一覧を表示", "完成条件ID"),
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, reason):
                requirements(text)

    def test_index_mismatch(self):
        names, completed = requirements(self.docs["requirements.md"])
        files, cases = check_features(self.docs, names)
        for column, value, reason in [(3, "99", "画面番号"), (4, "99", "API番号"), (5, "unknown", "テーブル")]:
            with self.subTest(column=column), self.assertRaisesRegex(ValueError, reason):
                lines = self.docs[INDEX].splitlines()
                i = next(i for i, line in enumerate(lines) if line.startswith("| F-"))
                cells = lines[i].split("|")
                cells[column + 1] = value
                lines[i] = "|".join(cells)
                check_index({**self.docs, INDEX: "\n".join(lines)}, files, cases, completed)
        path = f"{FEATURES}/{next(iter(files.values()))}"
        with self.assertRaisesRegex(ValueError, "APIの記載"):
            check_index({**self.docs, path: ""}, files, cases, completed)

    def test_case_id_and_coverage_errors(self):
        design = {6: [(1, "| 条件ID | 受け入れ条件 |"), (2, "| --- | --- |"),
                      (3, "| F-01-AC01 | 表示できる |")]}
        header = [(1, "| " + " | ".join(CASES.split()) + " |"), (2, "| --- " * 6 + "|")]
        row = "| F-01-UT01 | F-01-AC01 | 1件 | 開く | 表示 | Vue |"
        for changes, reason in [
            ([row, row], "重複"),
            ([row.replace("UT01", "UT1")], "ケースID"),
            ([row.replace("AC01", "AC02")], "条件ID"),
            ([row.replace("表示", "")], "未記入"),
            ([], "確認ケース"),
            ([row], "検査区分"),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                quality = {5: header + list(enumerate(changes, 3))}
                feature_cases("F-01", "feature.md", design, "quality.md", quality)

    def test_scenario_errors(self):
        header = "| " + " | ".join(SCENARIOS.split()) + " |\n" + "| --- " * 7 + "|\n"
        row = "| ST-01 | C-01 | 初期 | 開く | 成功 | [F-01-UT01](features/list.md#ut) | PC |"
        cases = {"F-01-UT01": "features/list.md#ut"}
        for change, reason in [(row + "\n" + row, "重複"), (row.replace("UT01", "UT02"), "関連ケース"),
                               (row.replace("#ut", "#it"), "関連ケース"),
                               (row.replace("C-01", "C-99"), "完成条件"), ("", "総合テスト")]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                check_scenarios(markdown_lines(header + change), cases, {"C-01"})

    def test_invalid_json_examples(self):
        for text in ["", "```json\n{", "```json\n{,}\n```", "~~~json\n[NaN]\n~~~"]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "api.md"):
                check_json(text)

    def test_invalid_wireframes(self):
        ui = "[図](wireframes/x.svg)"
        for images in [{}, {"x.svg": "<svg>"}, {"x.svg": "<html/>"},
                       {"x.svg": '<svg xmlns="http://www.w3.org/2000/svg" aria-labelledby="missing"/>'}]:
            with self.subTest(images=images), self.assertRaises(ValueError):
                check_wireframes(ui, images)
