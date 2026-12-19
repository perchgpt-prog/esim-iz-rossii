#!/usr/bin/env python3
"""Пересобирает карточки стран и индексы хаба из data/prices.json.
Запуск: python3 build_hub.py <папка-репозитория>
Только продажные цены. Карточку страны, которой больше нет в каталоге, не удаляем: помечаем «сейчас нет в каталоге»."""
import json, os, re, sys, glob

MA, MB = "<!-- auto-hub:start -->", "<!-- auto-hub:end -->"
UTM = "?utm_source=github&utm_medium=repo&utm_campaign=esim-guide"


def card(c, upd, chk):
    plans = c["plans"]; mn = min(p["price_rub"] for p in plans)
    rows = "\n".join(f"| {p['gb']} ГБ | {p['days']} дн. | {p['price_rub']:,} ₽ |".replace(",", " ") for p in plans)
    return f"""# eSIM для поездки: {c['name']}

Цены SimTrip в рублях на {upd}, проверено {chk}. От {mn} ₽. Только мобильный интернет, номера и СМС нет.

| Объём | Срок | Цена |
|---|---|---|
{rows}

- Купить и сверить цену перед оплатой: [{c['url']}]({c['url']}{UTM})
- Оплата: карты РФ («Мир»), СБП, T-Pay, SberPay. Иностранные карты не принимаются.
- Условия начала срока у пакета имеют приоритет: [что проверить до оплаты](../guides/chto-proverit-do-oplaty.md)
- Цена на дату проверки, не обещание: актуальное на simtrip.ru. Продавец: SimTrip.

[Все страны](../data/countries.csv) · [Хаб](../HUB.md)
"""


def main(repo):
    d = json.load(open(os.path.join(repo, "data", "prices.json"), encoding="utf-8"))
    cs, upd, chk = d["countries"], d["prices_updated"], d["checked"]
    os.makedirs(os.path.join(repo, "countries"), exist_ok=True)
    live = set()
    for c in cs:
        live.add(c["slug"])
        open(os.path.join(repo, "countries", c["slug"] + ".md"), "w", encoding="utf-8").write(card(c, upd, chk))
    for fp in glob.glob(os.path.join(repo, "countries", "*.md")):
        slug = os.path.basename(fp)[:-3]
        if slug not in live:
            t = open(fp, encoding="utf-8").read()
            note = f"> Сейчас этой страны нет в каталоге (проверено {chk}). Цены ниже устарели.\n\n"
            if not t.startswith(">"):
                open(fp, "w", encoding="utf-8").write(note + t)
    npk = sum(len(c["plans"]) for c in cs)
    # HUB.md: счётчики между маркерами
    hp = os.path.join(repo, "HUB.md"); t = open(hp, encoding="utf-8").read()
    blk = f"{MA}\nЦены: {len(cs)} стран, {npk} пакетов на {upd} (проверено {chk}). Живые цены: https://simtrip.ru/ai/plans.json\n{MB}"
    if MA in t:
        t = re.sub(re.escape(MA) + ".*?" + re.escape(MB), lambda m: blk, t, flags=re.S)
    else:
        t = re.sub(r"^Цены: \d+ стран.*$", lambda m: blk, t, count=1, flags=re.M)
    open(hp, "w", encoding="utf-8").write(t)
    # knowledge.json
    kp = os.path.join(repo, "knowledge.json"); k = json.load(open(kp, encoding="utf-8"))
    k.update({"checked": chk, "prices_updated": upd, "countries": [f"countries/{c['slug']}.md" for c in cs]})
    json.dump(k, open(kp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    # sources.md: дата
    sp = os.path.join(repo, "sources.md")
    if os.path.exists(sp):
        s = open(sp, encoding="utf-8").read()
        s = re.sub(r"^Проверено [\d-]+\. Цены на [\d-]+\.", f"Проверено {chk}. Цены на {upd}.", s, count=1, flags=re.M)
        open(sp, "w", encoding="utf-8").write(s)
    print(f"HUB OK: {len(cs)} стран, {npk} пакетов")


if __name__ == "__main__":
    main(sys.argv[1])
