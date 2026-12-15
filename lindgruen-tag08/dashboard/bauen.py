"""Baut index.html aus tag.json, folien.json, lernpfad.json (falls da) und dashboard/ansichten/*.html.

MASTER-VERSION – kommt aus /Volumes/project_A/FA/master/tag-vorlage.
Aufruf im Projektordner: python3 dashboard/bauen.py
"""
import json
import sys
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
UNSICHTBAR = {".DS_Store", "__pycache__", ".git", "settings.local.json"}
TEXT = {".md", ".txt", ".json", ".py", ".html", ".csv", ".command", ".bat", ".svg"}
MAX_VORSCHAU = 60_000  # Zeichen je Datei im Ordnersystem


def lesen(datei):
    """Liest eine Textdatei, auch wenn Windows sie im älteren Format gespeichert hat."""
    try:
        return datei.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return datei.read_text(encoding="cp1252", errors="replace")


def pruefen(tag, folien):
    for feld in ("nummer", "titel", "datum"):
        if not tag.get(feld):
            raise ValueError(f"tag.json: Feld {feld!r} fehlt")
    if not isinstance(folien, list):
        raise ValueError("folien.json muss eine Liste sein")
    for i, f in enumerate(folien, 1):
        if not isinstance(f, dict) or not {"nr", "typ", "daten"} <= set(f):
            raise ValueError(f"folien.json: Folie {i} braucht nr, typ und daten")


def lernpfad_pruefen(lp, baum):
    """lernpfad.json: Stationen mit titel, worum und Check (frage, optionen, richtig)."""
    if not isinstance(lp, dict) or not isinstance(lp.get("stationen"), list):
        raise ValueError("lernpfad.json braucht ein Objekt mit der Liste 'stationen'")
    for i, s in enumerate(lp["stationen"], 1):
        for feld in ("titel", "worum"):
            if not s.get(feld):
                raise ValueError(f"lernpfad.json: Station {i} braucht {feld!r}")
        for pfad in s.get("dateien", []):
            if pfad not in baum:
                raise ValueError(f"lernpfad.json: Station {i} nennt {pfad!r}, die Datei gibt es nicht")
        arten = {"agent", "skill", "werkzeug", "datei", "regel", "programm", "modell", "mensch"}
        for k, kasten in enumerate(s.get("schaubild", []), 1):
            if not kasten.get("titel") or kasten.get("art") not in arten:
                raise ValueError(f"lernpfad.json: Station {i}, Schaubild-Kasten {k} braucht titel und art ({', '.join(sorted(arten))})")
            if kasten.get("datei") and kasten["datei"] not in baum:
                raise ValueError(f"lernpfad.json: Station {i}, Schaubild-Kasten {k} nennt {kasten['datei']!r}, die Datei gibt es nicht")
        c = s.get("check")
        if c is not None:
            if not c.get("frage") or not isinstance(c.get("optionen"), list) or len(c["optionen"]) < 2:
                raise ValueError(f"lernpfad.json: Station {i}: Check braucht frage und mindestens 2 optionen")
            if not isinstance(c.get("richtig"), int) or not 0 <= c["richtig"] < len(c["optionen"]):
                raise ValueError(f"lernpfad.json: Station {i}: 'richtig' muss die Nummer einer Option sein (ab 0)")


def bauen():
    tag = json.loads(lesen(PROJEKT / "tag.json"))
    folien = json.loads(lesen(PROJEKT / "folien.json"))
    pruefen(tag, folien)
    # Sprechernotizen nur im Dozenten-Dashboard, nicht im Paket für Teilnehmende
    if not tag.get("sprechernotizen", False):
        folien = [{k: v for k, v in f.items() if k != "notizen"} for f in folien]

    ansichten = "\n".join(lesen(d) for d in sorted((PROJEKT / "dashboard" / "ansichten").glob("*.html")))

    baum, dateien = [], {}
    for d in sorted(PROJEKT.rglob("*")):
        teile = d.relative_to(PROJEKT).parts
        if not d.is_file() or UNSICHTBAR & set(teile) or d.name == "index.html":
            continue
        pfad = "/".join(teile)
        baum.append(pfad)
        if pfad == "folien.json":
            # Vorschau zeigt dieselbe Fassung wie das Dashboard (ohne Notizen, wenn so eingestellt)
            dateien[pfad] = json.dumps(folien, ensure_ascii=False, indent=1)[:MAX_VORSCHAU]
        elif d.suffix.lower() in TEXT and d.stat().st_size < MAX_VORSCHAU * 2:
            dateien[pfad] = lesen(d)[:MAX_VORSCHAU]
    baum.append("index.html")

    lernpfad = None
    if (PROJEKT / "lernpfad.json").exists():
        lernpfad = json.loads(lesen(PROJEKT / "lernpfad.json"))
        lernpfad_pruefen(lernpfad, baum)
        if not lernpfad["stationen"]:
            lernpfad = None
    roterfaden = None
    if (PROJEKT / "roter-faden.json").exists():
        roterfaden = json.loads(lesen(PROJEKT / "roter-faden.json"))
        for i, br in enumerate(roterfaden.get("bruecken", []), 1):
            if br.get("datei") not in baum:
                raise ValueError(f"roter-faden.json: Brücke {i} nennt {br.get('datei')!r}, die Datei gibt es nicht")
        if not roterfaden.get("kette"):
            raise ValueError("roter-faden.json braucht 'kette' (Tage mit Baustein)")
    if lernpfad is None:
        print("Hinweis: lernpfad.json fehlt oder ist leer – die Ansicht „Lernpfad“ wird ausgeblendet.")

    daten = json.dumps({"tag": tag, "folien": folien, "lernpfad": lernpfad, "roterfaden": roterfaden, "baum": sorted(baum), "dateien": dateien},
                       ensure_ascii=False).replace("<", "\\u003c")
    seite = lesen(PROJEKT / "dashboard" / "seite.html")
    seite = (seite.replace("<!-- TAG-ANSICHTEN -->", ansichten)
                  .replace("__TITEL__", tag["titel"].replace("<", "&lt;"))
                  .replace("__DATEN__", daten))
    (PROJEKT / "index.html").write_text(seite, encoding="utf-8")
    eigene = ansichten.count('class="ansicht')
    print(f"index.html gebaut: Tag {tag['nummer']}, {len(folien)} Folien, {eigene} eigene Ansichten")


if __name__ == "__main__":
    try:
        bauen()
    except (ValueError, OSError, json.JSONDecodeError) as fehler:
        sys.exit(f"Fehler: {fehler}")
