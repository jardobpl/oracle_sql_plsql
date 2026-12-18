import re
from datetime import datetime
from pathlib import Path

KATALOG_ZRODEL = Path("zrodla") / "Oracle"
TYPY = ["Struktury", "Procedury"]
TYPY_STALY_SLASH = ["Procedury"]
WCIECIE = "    "

PLSQL_START = re.compile(
    r"^(CREATE\s+(OR\s+REPLACE\s+)?(EDITIONABLE\s+|NONEDITIONABLE\s+)?"
    r"(PROCEDURE|FUNCTION|PACKAGE|TRIGGER|TYPE)\b|DECLARE\b|BEGIN\b)"
)


def sortuj_po_nazwie(elementy):
    return sorted(elementy, key=lambda p: p.name.upper())


def pliki_sql(katalog: Path):
    return sortuj_po_nazwie(
        p for p in katalog.iterdir() if p.is_file() and p.suffix.lower() == ".sql"
    )


def istotne_linie(linie):
    return [l for l in linie if l.strip() and not l.strip().startswith("--")]


def fragment_mieszany(linie) -> bool:
    istotne = istotne_linie(linie)
    if not istotne:
        return False
    if PLSQL_START.match(istotne[0].strip().upper()):
        return False
    return sum(1 for l in istotne if l.rstrip().endswith(";")) >= 2


def separator(sciezka: Path):
    with open(sciezka, encoding="utf-8-sig") as f:
        linie = f.read().splitlines()

    fragmenty = []
    biezacy = []
    jest_slash = False

    for l in linie:
        if l.strip() == "/":
            jest_slash = True
            fragmenty.append(biezacy)
            biezacy = []
        else:
            biezacy.append(l)

    if not jest_slash:
        return ";", False

    uwaga = any(fragment_mieszany(f) for f in fragmenty) or bool(istotne_linie(biezacy))
    return "/", uwaga


def changeset(cs_id: str, sciezka_wzgl: str, sep: str, uwaga: bool) -> str:
    tekst = f"{WCIECIE}<!-- UWAGA: sprawdz separator -->\n" if uwaga else ""
    return tekst + (
        f'{WCIECIE}<changeSet author="${{userId}}" id="${{jiraId}}/{cs_id}" runOnChange="true">\n'
        f'{WCIECIE}<sqlFile path="{sciezka_wzgl}" splitStatements="true" endDelimiter="{sep}" '
        f'relativeToChangelogFile="true" encoding="utf-8" />\n'
        f'{WCIECIE}</changeSet>\n'
    )


def main() -> None:
    baza = Path(__file__).resolve().parent
    katalog = baza / KATALOG_ZRODEL

    naglowek = []
    linie = []
    licznik = 0

    if not katalog.is_dir():
        print(f"Uwaga: nie znaleziono katalogu {katalog}, pomijam struktury i procedury.")
        naglowek.append(
            "<!-- UWAGA: brak katalogu zrodla/Oracle, pominieto struktury i procedury -->\n\n"
        )
    else:
        for typ in TYPY:
            katalog_typu = katalog / typ
            if not katalog_typu.is_dir():
                print(f"Uwaga: brak katalogu {katalog_typu}, pomijam.")
                naglowek.append(f"<!-- UWAGA: brak katalogu zrodla/Oracle/{typ}, pominieto -->\n\n")
                continue

            schematy = sortuj_po_nazwie(d for d in katalog_typu.iterdir() if d.is_dir())

            for kat_schematu in schematy:
                pliki = pliki_sql(kat_schematu)
                if not pliki:
                    continue

                schemat = kat_schematu.name
                linie.append(f"<!-- {typ.upper()} {schemat} -->\n\n")

                for plik in pliki:
                    if typ in TYPY_STALY_SLASH:
                        sep, uwaga = "/", False
                    else:
                        sep, uwaga = separator(plik)
                    sciezka_wzgl = f"zrodla/Oracle/{typ}/{schemat}/{plik.name}"
                    linie.append(changeset(f"{schemat}.{plik.name}", sciezka_wzgl, sep, uwaga))
                    linie.append("\n")
                    licznik += 1

    pozostale = pliki_sql(baza)
    if pozostale:
        linie.append("<!-- POZOSTALE -->\n\n")
        for plik in pozostale:
            sep, uwaga = separator(plik)
            linie.append(changeset(plik.name, plik.name, sep, uwaga))
            linie.append("\n")
            licznik += 1

    if licznik == 0:
        print("Nie znaleziono zadnych plikow .sql.")
        return

    nazwa_wyniku = datetime.now().strftime("%Y%m%d_%H%M%S") + "_hd.xml"
    wynik = baza / nazwa_wyniku
    with open(wynik, "w", encoding="utf-8") as f:
        f.write("".join(naglowek + linie))

    print(f"Wygenerowano {licznik} wpisow changeSet do pliku: {wynik}")


if __name__ == "__main__":
    main()
