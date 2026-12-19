#!/usr/bin/env python3
"""Ежедневное обновление данных репозитория esim-iz-rossii.

Запуск:  python3 update_repo.py <папка-клон-репозитория> <plans.json (файл или URL)>
Печатает одну строку: CHANGED (есть правки, можно коммитить), NOCHANGE или ERROR.

Правила:
 - даты и файлы трогаем ТОЛЬКО если продажные цены реально изменились;
 - только продажные цены (закупки в источнике нет и в файлы не попадает);
 - ничего не удаляем: старые строки истории остаются, добавляется новая;
 - текст статьи с датой "на 16.12.2026" не переписываем: он честно привязан
   к своей дате. Добавляется отдельная строка "Таблица цен обновлена: ...".
"""
import csv, json, os, re, sys, urllib.request, datetime

MARK_A, MARK_B = "<!-- auto-prices:start -->", "<!-- auto-prices:end -->"
# цены, процитированные в тексте статьи: (slug, gb, days) -> (метка, цена в тексте)
PROSE = {("turkey", 5, 30): 329, ("turkey", 10, 30): 520, ("turkey", 20, 30): 1039,
         ("thailand", 5, 30): 500, ("egypt", 5, 30): 829, ("uae", 5, 30): 1399,
         ("vietnam", 5, 30): 659, ("indonesia", 5, 30): 460, ("sri-lanka", 5, 30): 839}


def load(src):
    if src.startswith("http"):
        req = urllib.request.Request(src, headers={"User-Agent": "simtrip-repo-updater"})
        return json.load(urllib.request.urlopen(req, timeout=30))
    return json.load(open(src, encoding="utf-8"))


def ru(d):  # 2026-12-17 -> 17.12.2026
    return datetime.date.fromisoformat(d).strftime("%d.%m.%Y")


def flat(cs):
    return {(c["slug"], p["gb"], p["days"]): p["price_rub"] for c in cs for p in c["plans"]}


def main(repo, src):
    new = load(src)
    ncs = [{"slug": c["slug"], "name": c.get("name") or c.get("country"),
            "url": c.get("url") or f"https://simtrip.ru/esim/{c['slug']}/",
            "plans": [{"gb": p["gb"], "days": p["days"], "price_rub": p["price_rub"]} for p in c["plans"]]}
           for c in new["countries"]]
    if not ncs or sum(len(c["plans"]) for c in ncs) < 300:
        print("ERROR: подозрительно мало пакетов в источнике, не трогаю"); return 2
    pj = os.path.join(repo, "data", "prices.json")
    old = json.load(open(pj, encoding="utf-8"))
    a, b = flat(old["countries"]), flat(ncs)
    if a == b:
        print("NOCHANGE"); return 0

    today = datetime.date.today().isoformat()
    upd = str(new.get("updated") or today)[:10]
    chg = [(k, a[k], b[k]) for k in b if k in a and a[k] != b[k]]
    added = [k for k in b if k not in a]
    gone = [k for k in a if k not in b]  # в файле сохраняем старые строки? нет: данные = срез сайта
    old.update({"prices_updated": upd, "checked": today, "countries": ncs})
    json.dump(old, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join(repo, "data", "prices.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["country_slug", "country", "gb", "days", "price_rub", "url", "checked"])
        for c in ncs:
            for p in c["plans"]:
                w.writerow([c["slug"], c["name"], p["gb"], p["days"], p["price_rub"], c["url"], today])
    with open(os.path.join(repo, "data", "countries.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["country_slug", "country", "url", "min_price_rub", "plans_count"])
        for c in ncs:
            w.writerow([c["slug"], c["name"], c["url"], min(p["price_rub"] for p in c["plans"]), len(c["plans"])])

    d = ru(today); du = ru(upd)
    line = f"Таблица цен ([data/prices.csv](data/prices.csv)) обновлена {d}, цены каталога SimTrip на {du}. Цены в тексте ниже привязаны к датам, которые в них указаны."
    for fn, prefix in (("README.md", "> "), ("FAQ.md", "> "), ("llms.txt", "> ")):
        p = os.path.join(repo, fn); t = open(p, encoding="utf-8").read()
        block = f"{MARK_A}\n{prefix}{line}\n{MARK_B}"
        if MARK_A in t:
            t = re.sub(re.escape(MARK_A) + ".*?" + re.escape(MARK_B), lambda m: block, t, flags=re.S)
        else:  # первый запуск: вставить после первой строки-цитаты (источник/проверено)
            lines = t.split("\n"); i = next((n for n, l in enumerate(lines) if l.startswith(">") or l.startswith("Источник:")), 0)
            lines.insert(i + 1, "\n" + block); t = "\n".join(lines)
        open(p, "w", encoding="utf-8").write(t)

    cf = os.path.join(repo, "CITATION.cff"); t = open(cf, encoding="utf-8").read()
    t = re.sub(r'date-released: "[\d-]+"', f'date-released: "{today}"', t); open(cf, "w", encoding="utf-8").write(t)

    # история: новая запись СВЕРХУ, старые остаются
    ch = os.path.join(repo, "CHANGELOG.md"); t = open(ch, encoding="utf-8").read()
    names = {c["slug"]: c["name"] for c in ncs}
    rows = [f"- {names.get(k[0], k[0])}, {k[1]} ГБ на {k[2]} дн.: {o} → {n} ₽" for k, o, n in sorted(chg)[:30]]
    more = f"\n- и ещё {len(chg) - 30} изменений цен" if len(chg) > 30 else ""
    entry = f"## {d}, обновление данных\n- Обновлены `data/prices.csv`, `data/prices.json`, `data/countries.csv`: цены каталога SimTrip на {du}.\n"
    entry += f"- Изменилась цена у {len(chg)} пакетов, новых пакетов {len(added)}, убрано {len(gone)}.\n" if True else ""
    entry += "\n".join(rows) + more + "\n- Текст статьи и сравнение с конкурентами не менялись.\n\n"
    t = t.replace("# История изменений\n\n", "# История изменений\n\n" + entry, 1)
    open(ch, "w", encoding="utf-8").write(t)

    drift = [f"{k[0]} {k[1]}GB/{k[2]}d: в тексте {PROSE[k]}, на сайте {b.get(k)}" for k in PROSE if b.get(k) != PROSE[k]]
    if drift:
        open(os.path.join(repo, ".prose-drift.txt"), "w").write("\n".join(drift))  # в .gitignore, для координатора
    import subprocess  # карточки стран хаба (если хаб подключён)
    bh = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_hub.py")
    if os.path.exists(bh) and os.path.exists(os.path.join(repo, "HUB.md")):
        subprocess.run([sys.executable, bh, repo], check=True, stdout=sys.stderr)
    print("CHANGED", len(chg), "изменено,", len(added), "новых,", len(gone), "убрано;", "DRIFT:" + "; ".join(drift) if drift else "текст-цены в силе")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
