#!/usr/bin/env python3
"""提出フォームの回答(CSV)を番号ごとにまとめ、主催者のAIの記録(台帳)と比べ、まだ読む冊子の一覧 NOW.csv を作り直す。
使い方: python3 -I tools/daily.py 回答.csv 出力フォルダ [台帳.tsv]
台帳にある冊子は参加者1人、ない冊子は参加者2人で読み終わりとする。比べるのはページ・日付・計上額の3つ。
台帳は、列名 pdf・頁・日付・額 を持つタブ区切り。
出力フォルダは、このリポジトリの外に置く(確認前の結果を公開しないため)。
"""
import csv, importlib.util, pathlib, re, sys, unicodedata
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
WINDOW = 100  # 1回の目標の冊数
SKIP = {"R7-11-1"}  # 形が違う一覧表。主催者が別に読む
spec = importlib.util.spec_from_file_location("compare", ROOT / "tools/compare.py")
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)


def pick(row, word):
    return next((v or "" for k, v in row.items() if k and word in k), "")


def slim(rows):
    """ページ・日付・計上額だけにし、支払いのないページの行を除く"""
    c = Counter()
    for (_, page, date, _, money), n in rows.items():
        if money not in ("", "-", "なし", "記載なし"):
            c[(page, date, money)] += n
    return c


def ledger_date(s):
    """台帳の日付を直す。30430 は令和3年4月30日、210415 は2021年4月15日"""
    t = cmp.norm(s)
    if m := re.fullmatch(r"(\d)(\d\d)(\d\d)", t):
        return f"{2018 + int(m[1])}-{m[2]}-{m[3]}"
    if m := re.fullmatch(r"(2\d)(\d\d)(\d\d)", t):
        return f"20{m[1]}-{m[2]}-{m[3]}"
    return cmp.date(t)


def ledger(path, books):
    no = {b["PDFのURL"].rsplit("/", 1)[-1].removesuffix(".pdf").lower(): b["番号"] for b in books}
    got = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            n = no.get(r["pdf"].strip().removesuffix(".pdf").lower())
            if n:
                got.setdefault(n, Counter())[(cmp.norm(r["頁"]), ledger_date(r["日付"]), cmp.money(r["額"]))] += 1
    return got


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    out = pathlib.Path(sys.argv[2]).resolve()
    if out.is_relative_to(ROOT):
        sys.exit("出力フォルダはリポジトリの外にしてください")
    out.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "ASSIGN.csv", encoding="utf-8-sig", newline="") as f:
        books = list(csv.DictReader(f))
    known = {b["番号"] for b in books}
    base = ledger(sys.argv[3], books) if len(sys.argv) == 4 else {}
    need = lambda no: 1 if no in base else 2
    got, bad = {}, []
    csv.field_size_limit(10**8)
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), 2):
            no = unicodedata.normalize("NFKC", pick(r, "担当の番号")).strip().upper()
            who = unicodedata.normalize("NFKC", pick(r, "アカウント名")).strip().lstrip("@").lower()
            text = re.sub(r"^\s*```\w*\s*|\s*```\s*$", "", pick(r, "全文")).lstrip("\ufeff")
            p = out / f"回答{i}行目.csv"
            p.write_text(text, encoding="utf-8-sig")
            try:
                rows = cmp.load(p)
                if no not in known or not who:
                    raise SystemExit("番号かアカウント名が正しくありません")
                if {k[0].upper() for k in rows} != {no}:
                    raise SystemExit("表の中の番号が、担当の番号と違います")
            except SystemExit as e:
                bad.append((i, no, str(e)))
                continue
            got.setdefault(no, {})[who] = slim(rows)  # 同じ人の出し直しは新しい方を使う
    with open(out / "見比べ.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["番号", "参加者の人数", "比べた相手", "一致した行", "違う行", "次にすること"])
        for no, by in sorted(got.items()):
            t = list(by.values())
            if no in base:
                t.insert(0, base[no])
            if len(t) < 2:
                w.writerow([no, 1, "", "", "", "2人目を待つ"])
                continue
            same = sum((t[0] & t[1]).values())
            diff = sum((t[0] - t[1]).values()) + sum((t[1] - t[0]).values())
            w.writerow([no, len(by), "台帳" if no in base else "参加者どうし", same, diff, "別のAIが元のPDFを読み直す" if diff else "主催者が目で確かめる"])
    with open(out / "使えない提出.csv", "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([("回答の行", "番号", "理由"), *bad])
    left = [b for b in books if b["番号"] not in SKIP and len(got.get(b["番号"], {})) < need(b["番号"])][:WINDOW]
    with open(ROOT / "NOW.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["番号", "PDFのURL"])
        w.writerows([b["番号"], b["PDFのURL"]] for b in left)
    done = sum(len(v) >= need(n) for n, v in got.items())
    print(f"読み終わり {done}冊 / 2人目待ち {len(got) - done}冊 / 全体 {len(books)}冊 / 台帳にある {len(base)}冊 / 使えない提出 {len(bad)}件")


if __name__ == "__main__":
    main()
