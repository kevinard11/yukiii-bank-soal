import fitz, sys, re, unicodedata as u
import json, random, pathlib

out = pathlib.Path("backend/bank")
bank = []
extra = {
    "13.25": [
        "It leverages a RADIUS server to grant user access to a reverse Telnet session",
        "It verifies the user before granting access to the device",
    ],
    "14.28": ["used on-premise and/or cloud-based"],
    "14.54": ["requires a special adapter for PoE"],
    "15.51": ["operates on OSI Layer 5"],
    "15.62": ["perimeter edge"],
    "15.120": ["no error checking"],
    "16.21": ["/28", "25", "/27", "110"],
    "16.27": ["belongs to OSI Layer 3"],
}
doc = fitz.open(sys.argv[1])
lines = []
for i, p in enumerate(doc):
    for b in p.get_text("dict", flags=0)["blocks"]:
        for l in b["lines"]:
            s = u.normalize("NFKC", "".join(t["text"] for t in l["spans"])).strip()
            if s:
                lines.append((i, l["bbox"], s))
starts = [k for k, (_, _, s) in enumerate(lines) if re.match(r"Question \d+", s)]
part = 12
for k, end in zip(starts, starts[1:] + [len(lines)]):
    num = int(lines[k][2].split()[1])
    if num == 1:
        part += 1
    id = f"{part}.{num}"
    a = next(j for j in range(k, end) if lines[j][2].startswith("Answer:"))
    prompt = "\n".join(t for _, _, t in lines[k + 1 : a])
    ans = lines[a][2][7:].strip()
    opts = re.findall("(?m)^([A-G])\\.", prompt)
    tail = (
        "\n".join(t for _, _, t in lines[a + 1 : end])
        .split("Explanation")[0]
        .split("CCNA – New")[0]
    )

    def pics(start, stop):
        i, b, _ = lines[start]
        j, c, _ = lines[stop]
        return [
            (p, z["bbox"])
            for p in range(i, j + 1)
            for z in doc[p].get_image_info()
            if (p > i or z["bbox"][1] >= b[1]) and (p < j or z["bbox"][1] < c[1])
        ]

    images = pics(k, a)
    q = dict(
        id=id,
        page=lines[k][0] + 1,
        images=[],
        active="repeated" not in lines[k][2] and "?" not in ans,
    )
    if ans:
        parts = re.split(r"(?m)^[A-G]\.", prompt)
        key = ans.replace("(?)", "").split()
        assert set(key) <= set(opts)
        q.update(
            kind="choice",
            prompt=parts[0].strip(),
            items=[v.strip() for v in parts[1:]],
            key=[opts.index(v) for v in key],
        )
        assert all(q["items"])
    else:
        images = images[:-1]
        pairs = {}
        if id in "13.27 13.38 13.67 14.9 14.86 15.62 15.90 15.103 16.21 16.30".split():
            for row in (
                tail.split("===")[0]
                .replace("from the\npayload", "from the payload")
                .replace("nondefault\nVLAN", "nondefault VLAN")
                .strip()
                .splitlines()
            ):
                group, item = row.lstrip("+ ").split(": ", 1)
                if id in ["16.21", "14.86"]:
                    group, item = item, group
                pairs[item] = group
        else:
            for row in tail.strip().splitlines():
                if row.startswith("+"):
                    pairs[row[1:].strip()] = group
                else:
                    group = row.rstrip(":")
        if id == "14.54":
            prompt = "Drag and drop the characteristics onto the corresponding wireless device. Not all options are used."
        groups = list(dict.fromkeys(pairs.values()))
        items = list(pairs) + extra.get(id, [])
        random.Random(id).shuffle(items)
        q.update(
            kind="match",
            prompt=prompt,
            items=items,
            groups=groups,
            key=[groups.index(pairs[x]) if x in pairs else -1 for x in items],
        )
        print(id, len(items), len(groups))
    for n, (p, b) in enumerate(images):
        name = f"{id}-{n}.png"
        doc[p].get_pixmap(matrix=fitz.Matrix(2, 2), clip=b).save(
            str(out / "images" / name)
        )
        q["images"].append(name)
    bank.append(q)
(out / "ccna.json").write_text(json.dumps(bank, ensure_ascii=False, indent=2))
print(len(bank), sum(q["active"] for q in bank), sum(len(q["images"]) for q in bank))
