#!/usr/bin/env python3
"""同じPDFを読んだ2人の記入表を比べ、違う行を書き出す。
使い方: python3 -I tools/compare.py A.csv B.csv [出力.csv]
"""
import csv, re, sys, unicodedata
from collections import Counter


def norm(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or ""))


def money(s):
    t = re.sub(r"[,円¥\\]", "", norm(s))
    return str(int(t)) if re.fullmatch(r"-?\d+", t) else t


def date(s):
    t = norm(s)
    m = re.fullmatch(r"(?:令和|R|r)(\d+|元)[年./-](\d+)[月./-](\d+)日?", t)
    if m:
        y = 2018 + (1 if m[1] == "元" else int(m[1]))
        return f"{y}-{int(m[2]):02}-{int(m[3]):02}"
    m = re.fullmatch(r"(\d{4})[年./-](\d+)[月./-](\d+)日?", t)
    m = m or re.fullmatch(r"(20\d\d)(\d\d)(\d\d)", t)
    return f"{m[1]}-{int(m[2]):02}-{int(m[3]):02}" if m else t


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    need = ["PDFファイル名", "ページ", "支払日", "領収書の額", "計上額"]
    missing = [c for c in need if not rows or c not in rows[0]]
    if missing:
        sys.exit(f"{path}: 行がないか、列が足りません: {missing}")
    return Counter(
        (norm(r["PDFファイル名"]), norm(r["ページ"]), date(r["支払日"]),
         money(r["領収書の額"]), money(r["計上額"])) for r in rows)


def total(rows):
    return sum(int(k[4]) * n for k, n in rows.items() if re.fullmatch(r"-?\d+", k[4]))


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    a, b = load(sys.argv[1]), load(sys.argv[2])
    diff = [("1人目だけ", *k) for k in (a - b).elements()]
    diff += [("2人目だけ", *k) for k in (b - a).elements()]
    diff.sort(key=lambda d: (d[1], int(d[2]) if d[2].isdigit() else 0, d[0]))
    print(f"一致 {sum((a & b).values())}行 / 違い {len(diff)}行")
    print(f"計上額の合計 1人目 {total(a):,}円 / 2人目 {total(b):,}円")
    out = open(sys.argv[3], "w", encoding="utf-8-sig", newline="") if len(sys.argv) == 4 else sys.stdout
    w = csv.writer(out)
    w.writerow(["どちらの表", "PDFファイル名", "ページ", "支払日", "領収書の額", "計上額"])
    w.writerows(diff)


if __name__ == "__main__":
    main()
