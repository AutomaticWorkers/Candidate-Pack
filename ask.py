"""CLI chat: python ask.py   (commands: /reload [folder], /filters, /reset, /quit)"""
import json
import sys

import metrics as M
from agent import Assistant

sys.stdout.reconfigure(encoding="utf-8")


def show(res):
    for t in res["trace"]:
        print(f"\n  >> TOOL {t['tool']}  params={json.dumps(t['input'], ensure_ascii=False)}")
        out = json.dumps(t["output"], ensure_ascii=False, default=str)
        print("  << DATA", out[:1500] + (" ..." if len(out) > 1500 else ""))
    print("\n" + res["answer"] + f"\n\n[carried filters: {res['filters'] or 'none'}]\n")


def main():
    store = M.DataStore("data")
    bot = Assistant(store)
    print(f"Data {store.current.meta['version']} · months {store.current.meta['months']} · model {bot.model}")
    for q in sys.argv[1:]:          # questions as arguments -> scripted demo
        print(f"\n### {q}")
        if q.startswith(("/reload", "!reload")):
            print("Reloaded:", store.reload(q.split(maxsplit=1)[1] if " " in q else None)["headline"])
            continue
        show(bot.ask(q))
    if len(sys.argv) > 1:
        return
    while True:
        q = input("you> ").strip()
        if q in ("/quit", "/exit"):
            break
        if q.startswith("/reload"):
            d = store.reload(q.split(maxsplit=1)[1] if " " in q else None)
            print("Reloaded:", d["headline"])
            continue
        if q == "/filters":
            print(bot.context["filters"] or "none")
            continue
        if q == "/reset":
            bot.reset()
            print("conversation and filters cleared")
            continue
        if q:
            show(bot.ask(q))


if __name__ == "__main__":
    main()
