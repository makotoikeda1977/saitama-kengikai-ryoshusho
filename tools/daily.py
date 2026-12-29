#!/usr/bin/env python3
"""提出フォームの回答(CSV)を番号ごとにまとめ、2人の表を比べ、まだ読む冊子の一覧 NOW.csv を作り直す。
使い方: python3 -I tools/daily.py 回答.csv 出力フォルダ
出力フォルダは、このリポジトリの外に置く(確認前の結果を公開しないため)。
"""
import csv, importlib.util, io, pathlib, re, sys, unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
WINDOW = 100  # 1回の目標の冊数
spec = importlib.util.spec_from_file_location("compare", ROOT / "tools/compare.py")
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)


def pick(row, word):
    return next((v or "" for k, v in row.items() if k and word in k), "")


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    out = pathlib.Path(sys.argv[2]).resolve()
    if out.is_relative_to(ROOT):
        sys.exit("出力フォルダはリポジトリの外にしてください")
    out.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "ASSIGN.csv", encoding="utf-8-sig", newline="") as f:
        books = list(csv.DictReader(f))
    known = {b["番号"] for b in books}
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
            got.setdefault(no, {})[who] = rows  # 同じ人の出し直しは新しい方を使う
    with open(out / "見比べ.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["番号", "読んだ人数", "一致した行", "違う行", "次にすること"])
        for no, by in sorted(got.items()):
            t = list(by.values())
            if len(t) < 2:
                w.writerow([no, 1, "", "", "2人目を待つ"])
                continue
            same = sum((t[0] & t[1]).values())
            diff = sum((t[0] - t[1]).values()) + sum((t[1] - t[0]).values())
            w.writerow([no, len(t), same, diff, "別のAIが元のPDFを読み直す" if diff else "主催者が目で確かめる"])
    with open(out / "使えない提出.csv", "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([("回答の行", "番号", "理由"), *bad])
    left = [b for b in books if len(got.get(b["番号"], {})) < 2][:WINDOW]
    with open(ROOT / "NOW.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["番号", "PDFのURL"])
        w.writerows([b["番号"], b["PDFのURL"]] for b in left)
    done = sum(len(v) >= 2 for v in got.values())
    print(f"2人とも読んだ {done}冊 / 1人だけ {len(got) - done}冊 / 全体 {len(books)}冊 / 使えない提出 {len(bad)}件")


if __name__ == "__main__":
    main()
