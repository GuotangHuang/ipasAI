"""iPAS 四層表達訓練：排程與進度。只用標準函式庫，資料在 尚未整理/訓練/。"""
import argparse, datetime as dt, json, os, sys
from pathlib import Path

for s in (sys.stdin, sys.stdout, sys.stderr):
    s.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[3]
BASE = Path(os.environ.get("IPAS_TRAIN_DIR", ROOT / "尚未整理" / "訓練"))
MINE = BASE / "個人進度"  # 獨立的私人 git repo，主專案不追蹤
STATE, LOGS = MINE / "進度.json", MINE / "紀錄"
LAYERS = {1: "概述", 2: "比喻", 3: "架構", 4: "應用"}
GAPS = [1, 3, 7, 14, 30, 60]  # 複習間隔（天）
PASS = 2
TODAY = dt.date.fromisoformat(os.environ.get("IPAS_TODAY", dt.date.today().isoformat()))

graph = json.loads((BASE / "知識圖.json").read_text(encoding="utf-8"))
NODE = {n["id"]: n for n in graph}
state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"track": None, "nodes": {}}


def save():
    MINE.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE)


def st(i):
    return state["nodes"].get(i, {})


def done(i):
    return bool(st(i).get("learned") or st(i).get("skipped"))


def scope():
    subs = {"L21"} | ({state["track"]} if state["track"] else set())
    return [n for n in graph if subs & set(n["need"])]


def due():
    r = [n for n in graph if st(n["id"]).get("learned") and st(n["id"])["due"] <= TODAY.isoformat()]
    return sorted(r, key=lambda n: st(n["id"])["due"])


def next_layer(i):
    s = st(i).get("scores", {})
    return next((k for k in LAYERS if s.get(str(k), 0) < PASS), None)


def review_layer(i):
    s = st(i)
    weak = [k for k in LAYERS if s["scores"].get(str(k), 0) < PASS]
    return weak[0] if weak else s.get("reviews", 0) % 4 + 1


def show(i):
    n, s = NODE[i], st(i)
    print(f"[{i}] {n['title']}（{n['kind']}，第 {n['order']} 個）")
    print("先備：" + ("、".join(f"{NODE[p]['title']}{'✓' if done(p) else '（未完成）'}" for p in n["prereqs"]) or "無"))
    if n["covers"]:
        print("涵蓋：" + "；".join(n["covers"]))
    print("教材：" + ("、".join(n["files"]) or "無（地基單元，由教練講解）"))
    if n["files"]:
        print(f"相關章節考題合計：{n['chapter_exam_total']}（三場，章層級，非此知識點專屬）")
    print("得分：" + "　".join(f"{LAYERS[k]} {s.get('scores', {}).get(str(k), '-')}" for k in LAYERS))
    for w in s.get("weak", [])[-3:]:
        print("弱點：" + w)


def log(i, kind, layer, score):
    raw = "" if sys.stdin.isatty() else sys.stdin.read()
    d = json.loads(raw) if raw.strip() else {}
    if d.get("weak"):
        state["nodes"][i].setdefault("weak", []).append(f"{TODAY} {LAYERS[layer]}：{d['weak']}")
    LOGS.mkdir(parents=True, exist_ok=True)
    f = LOGS / f"{i}.md"
    if not f.exists():
        f.write_text(f"# {NODE[i]['title']}\n", encoding="utf-8")
    with f.open("a", encoding="utf-8") as h:
        h.write(f"\n## {TODAY} {kind}・{LAYERS[layer]}：{score}/3\n\n**我的說法：** {d.get('answer', '（未記錄）')}\n\n**回饋：** {d.get('feedback', '')}\n")


def main():
    p = argparse.ArgumentParser()
    c = p.add_subparsers(dest="cmd", required=True)
    c.add_parser("next"); c.add_parser("status")
    for name in ("show", "skip"):
        c.add_parser(name).add_argument("id", choices=NODE, metavar="ID")
    c.add_parser("find").add_argument("word")
    c.add_parser("track").add_argument("subject", choices=["L22", "L23"])
    for name in ("record", "review"):
        q = c.add_parser(name)
        q.add_argument("id", choices=NODE, metavar="ID")
        q.add_argument("layer", type=int, choices=LAYERS)
        q.add_argument("score", type=int, choices=range(4))
    a = p.parse_args()

    if a.cmd == "next":
        d = due()
        print(f"到期複習：{len(d)} 個")
        for n in d[:5]:
            print(f"  複習 {n['id']} {n['title']} → 抽考第 {review_layer(n['id'])} 層「{LAYERS[review_layer(n['id'])]}」")
        rest = [n for n in scope() if not done(n["id"])]
        rest.sort(key=lambda n: (not st(n["id"]).get("scores"), n["order"]))
        if rest:
            i = rest[0]["id"]
            print(f"\n新進度：從第 {next_layer(i)} 層「{LAYERS[next_layer(i)]}」開始")
            show(i)
        else:
            print("\n範圍內的新單元都完成了。")
    elif a.cmd == "status":
        sc = scope(); k = sum(done(n["id"]) for n in sc)
        print(f"範圍：L21{' + ' + state['track'] if state['track'] else '（專業科目未選）'}\n完成：{k}/{len(sc)}　到期複習：{len(due())}")
        for n in sc:
            s = st(n["id"])
            if s.get("scores") and not done(n["id"]):
                print(f"進行中：{n['id']} {n['title']}（下一層：{LAYERS[next_layer(n['id'])]}）")
        for n in graph:
            for w in st(n["id"]).get("weak", [])[-1:]:
                print(f"最近弱點：{n['title']}｜{w}")
    elif a.cmd == "show":
        show(a.id)
    elif a.cmd == "find":
        for n in graph:
            if a.word.lower() in (n["title"] + "；".join(n["covers"])).lower():
                print(n["id"], n["title"], "✓" if done(n["id"]) else "")
    elif a.cmd == "track":
        state["track"] = a.subject; save(); print("專業科目：" + a.subject)
    elif a.cmd == "skip":
        state["nodes"].setdefault(a.id, {})["skipped"] = TODAY.isoformat(); save(); print("已跳過：" + NODE[a.id]["title"])
    elif a.cmd == "record":
        if st(a.id).get("learned"):
            sys.exit("這個單元已完成，請用 review")
        if a.layer > next_layer(a.id):
            sys.exit(f"請先通過第 {next_layer(a.id)} 層「{LAYERS[next_layer(a.id)]}」")
        s = state["nodes"].setdefault(a.id, {}); s.setdefault("scores", {})[str(a.layer)] = a.score
        log(a.id, "學習", a.layer, a.score)
        n = next_layer(a.id)
        if n is None:
            s.update(learned=TODAY.isoformat(), stage=0, reviews=0, due=(TODAY + dt.timedelta(GAPS[0])).isoformat())
            print(f"四層全過，{s['due']} 第一次複習")
        else:
            print(f"下一步：第 {n} 層「{LAYERS[n]}」")
        save()
    elif a.cmd == "review":
        s = st(a.id)
        if not s.get("learned"):
            sys.exit("這個單元還沒學完，請用 record")
        was_due = s["due"] <= TODAY.isoformat()
        s["scores"][str(a.layer)] = a.score; s["reviews"] += 1
        log(a.id, "複習", a.layer, a.score)
        if a.score < PASS:
            s["stage"] = 0
        elif was_due:
            s["stage"] = min(s["stage"] + 1, len(GAPS) - 1)
        if was_due or a.score < PASS:
            s["due"] = (TODAY + dt.timedelta(GAPS[s["stage"]])).isoformat()
        save(); print("下次複習：" + s["due"])


main()
