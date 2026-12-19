#!/usr/bin/env python3
"""
Rigenera index.html a partire da template.html e dai PDF in Risorse/.

Cosa fa:
  - Legge dal template i blocchi <!-- FASE:Nome --> ... <!-- /FASE -->,
    scritti in ordine cronologico (dal più vecchio al più recente).
  - La FASE ATTUALE è la più recente che ha almeno un PDF in Risorse/Nome/:
    non va scritta da nessuna parte, cambia da sola quando pubblicate il
    primo documento della fase successiva.
  - Mostra solo la fase attuale (SOLO_FASE_ATTUALE = True) oppure tutte le
    fasi fino a quella attuale, la più recente in alto. Le fasi future, che
    non hanno ancora documenti, non vengono mostrate.
  - In ogni fase:
      * i PDF direttamente in Risorse/Nome/ vanno in un riquadro a larghezza
        intera, ogni sotto-cartella diventa un riquadro col suo nome;
      * dentro ogni riquadro i documenti più recenti stanno in alto: prima
        quelli con una data AAAA-MM-GG nel nome, dal più recente, poi gli
        altri in ordine alfabetico.
  - I badge di versione vengono letti da Risorse/<Fase>/versioni.json.

Uso (dalla cartella Documentazione):
  python genera_sito.py

Richiede solo Python 3 (libreria standard).
"""

import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

# ---------------------------------------------------------------------------
# Configurazione
# ---------------------------------------------------------------------------

# True  -> il sito mostra solo la fase attuale.
# False -> mostra tutte le fasi fino a quella attuale, la più recente in alto.
SOLO_FASE_ATTUALE = False

CARTELLA_RISORSE = "Risorse"

# Titolo del riquadro con i PDF che stanno direttamente nella cartella di fase.
TITOLO_DOCUMENTI_PRINCIPALI = "Documenti di {fase}"

# Ordine dei riquadri delle sottocartelle (maiuscole/minuscole non contano);
# quelle non elencate seguono in ordine alfabetico.
ORDINE_SOTTOCARTELLE = ["Documenti esterni", "Documenti interni",
                        "Verbali interni", "Verbali esterni"]

# Sottocartelle in cui non mostrare il badge di versione.
SENZA_VERSIONE = {"verbali interni", "verbali esterni"}

ICONA = "🔵"

# ---------------------------------------------------------------------------

BLOCCO_FASE = re.compile(
    r"^[ \t]*<!--\s*FASE:\s*(.+?)\s*-->[ \t]*\n(.*?)^[ \t]*<!--\s*/FASE\s*-->[ \t]*\n?",
    re.MULTILINE | re.DOTALL)
SEGNAPOSTO_DOCUMENTI = re.compile(r"^([ \t]*)<!--\s*DOCUMENTI\s*-->[ \t]*$", re.MULTILINE)
SEGNAPOSTO_NAVIGAZIONE = re.compile(r"^([ \t]*)<!--\s*NAVIGAZIONE\s*-->[ \t]*\n", re.MULTILINE)
INTESTAZIONE_TEMPLATE = re.compile(r"<!--\s*TEMPLATE DEL SITO.*?-->\n", re.DOTALL)
ID_SEZIONE = re.compile(r'<section\b[^>]*\bid="([^"]+)"')
DATA = re.compile(r"\d{4}-\d{2}-\d{2}")
AVVISO = ("<!-- FILE GENERATO AUTOMATICAMENTE da genera_sito.py: "
          "non modificarlo a mano, modifica template.html -->\n")


# ----------------------------- documenti ------------------------------------

def ordina_pdf(pdfs):
    """Più recenti in alto: prima i file con una data nel nome (dalla più
    recente), poi quelli senza data in ordine alfabetico."""
    con_data = [p for p in pdfs if DATA.search(p.stem)]
    senza_data = [p for p in pdfs if not DATA.search(p.stem)]
    senza_data.sort(key=lambda p: p.stem.lower())
    con_data.sort(key=lambda p: p.stem.lower())                              # a parità di data: alfabetico
    con_data.sort(key=lambda p: DATA.search(p.stem).group(0), reverse=True)  # data più recente in alto
    return con_data + senza_data


def ordina_sottocartelle(cartelle):
    ordine = [nome.lower() for nome in ORDINE_SOTTOCARTELLE]

    def chiave(c):
        nome = c.name.lower()
        return (0, ordine.index(nome), "") if nome in ordine else (1, 0, nome)
    return sorted(cartelle, key=chiave)


def riquadro(titolo, pdfs, radice, cartella_fase, versioni, mostra_versione,
             larghezza_intera, rientro):
    r = lambda n: rientro + "    " * n
    classe = "card full-width" if larghezza_intera else "card"
    righe = [f'{r(0)}<div class="{classe}">',
             f'{r(1)}<h3>{html.escape(titolo)}</h3>',
             f'{r(1)}<ul class="doc-list">']
    for pdf in ordina_pdf(pdfs):
        rel = pdf.relative_to(radice).as_posix()
        righe += [f'{r(2)}<li>',
                  f'{r(3)}<a href="{html.escape(quote(rel))}" target="_blank" rel="noopener">',
                  f'{r(4)}<span class="doc-icon">{ICONA}</span>',
                  f'{r(4)}<span class="doc-title">{html.escape(pdf.stem)}</span>']
        versione = versioni.get(pdf.relative_to(cartella_fase).as_posix())
        if versione and mostra_versione:
            versione = versione if versione.lower().startswith("v") else "v" + versione
            righe.append(f'{r(4)}<span class="doc-badge">{html.escape(versione)}</span>')
        righe += [f'{r(3)}</a>', f'{r(2)}</li>']
    righe += [f'{r(1)}</ul>', f'{r(0)}</div>']
    return righe


def genera_riquadri(fase, rientro, radice):
    cartella = radice / CARTELLA_RISORSE / fase
    righe = []
    if cartella.is_dir():
        file_versioni = cartella / "versioni.json"
        versioni = (json.loads(file_versioni.read_text(encoding="utf-8"))
                    if file_versioni.exists() else {})
        principali = [p for p in cartella.glob("*.pdf") if p.is_file()]
        if principali:
            righe += riquadro(TITOLO_DOCUMENTI_PRINCIPALI.format(fase=fase), principali,
                              radice, cartella, versioni, True, True, rientro)
        sottocartelle = [c for c in cartella.iterdir() if c.is_dir() and any(c.rglob("*.pdf"))]
        for sotto in ordina_sottocartelle(sottocartelle):
            righe += riquadro(sotto.name, list(sotto.rglob("*.pdf")), radice, cartella,
                              versioni, sotto.name.lower() not in SENZA_VERSIONE, False, rientro)
    if not righe:
        righe = [f'{rientro}<div class="card empty-state">',
                 f'{rientro}    <p>Nessun documento ancora presente in questa sezione.</p>',
                 f'{rientro}</div>']
    return "\n".join(righe)


# ------------------------------- fasi ---------------------------------------

def ha_pdf(radice, fase):
    cartella = radice / CARTELLA_RISORSE / fase
    return cartella.is_dir() and any(cartella.rglob("*.pdf"))


def navigazione(rientro, fasi_mostrate):
    """Barra con i link alle fasi mostrate; vuota se ce n'è una sola."""
    if len(fasi_mostrate) <= 1:
        return ""
    r = lambda n: rientro + "    " * n
    righe = [f'{r(0)}<!-- BARRA DI NAVIGAZIONE RAPIDA -->',
             f'{r(0)}<nav class="section-nav">',
             f'{r(1)}<div class="container nav-links">']
    for nome, id_sezione in fasi_mostrate:
        righe.append(f'{r(2)}<a href="#{html.escape(id_sezione)}">{html.escape(nome)}</a>')
    righe += [f'{r(1)}</div>', f'{r(0)}</nav>']
    return "\n".join(righe) + "\n"


def main():
    radice = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    template = (radice / "template.html").read_text(encoding="utf-8")

    blocchi = list(BLOCCO_FASE.finditer(template))
    if not blocchi:
        sys.exit("Errore: template.html non contiene blocchi <!-- FASE:... --> ... <!-- /FASE -->.\n"
                 "Probabilmente è la versione vecchia del template: sostituiscila con quella nuova.")
    for prima, dopo in zip(blocchi, blocchi[1:]):
        if template[prima.end():dopo.start()].strip():
            sys.exit("Errore: in template.html c'è del testo tra due blocchi FASE. "
                     "Spostalo dentro un blocco o fuori dal gruppo di blocchi.")

    fasi = [b.group(1) for b in blocchi]                  # ordine cronologico
    con_documenti = [f for f in fasi if ha_pdf(radice, f)]
    attuale = con_documenti[-1] if con_documenti else fasi[0]
    indice_attuale = fasi.index(attuale)

    if SOLO_FASE_ATTUALE:
        da_mostrare = [indice_attuale]
    else:
        da_mostrare = list(range(indice_attuale, -1, -1))  # dalla più recente

    sezioni, fasi_mostrate = [], []
    for i in da_mostrare:
        nome, contenuto = blocchi[i].group(1), blocchi[i].group(2)
        contenuto = SEGNAPOSTO_DOCUMENTI.sub(
            lambda m: genera_riquadri(nome, m.group(1), radice), contenuto)
        sezioni.append(contenuto)
        trovato = ID_SEZIONE.search(contenuto)
        fasi_mostrate.append((nome, trovato.group(1) if trovato else nome.lower()))

    pagina = (template[:blocchi[0].start()]
              + "\n".join(sezioni)
              + template[blocchi[-1].end():])
    pagina = SEGNAPOSTO_NAVIGAZIONE.sub(
        lambda m: navigazione(m.group(1), fasi_mostrate), pagina, count=1)
    pagina = INTESTAZIONE_TEMPLATE.sub("", pagina, count=1)
    pagina = pagina.replace("<!DOCTYPE html>\n", "<!DOCTYPE html>\n" + AVVISO, 1)

    (radice / "index.html").write_text(pagina, encoding="utf-8")

    # Avvisa se ci sono PDF in cartelle che il template non conosce.
    risorse = radice / CARTELLA_RISORSE
    if risorse.is_dir():
        for c in sorted(risorse.iterdir()):
            if c.is_dir() and c.name not in fasi and any(c.rglob("*.pdf")):
                print(f"Attenzione: {CARTELLA_RISORSE}/{c.name}/ contiene PDF ma in template.html "
                      f"non c'è un blocco <!-- FASE:{c.name} -->")

    print(f"index.html rigenerato. Fase attuale: {attuale}. "
          f"Fasi mostrate: {', '.join(n for n, _ in fasi_mostrate)}.")


if __name__ == "__main__":
    main()