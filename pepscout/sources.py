"""Downloading public peptide data: APD (sequences) and DBAASP (sequences + MIC).

Honesty notes (also shown in the app):

* APD downloads are plain FASTA lists of peptides with known activity. They carry NO MIC
  values and NO inactive peptides, so on their own they can be screened but cannot train or
  test a model.
* DBAASP is read through its public REST endpoints. The field names below follow the
  published API description; they have been exercised only against saved sample responses
  because the build sandbox cannot reach dbaasp.org. ``diagnose_dbaasp`` prints what the live
  service really returns so any mismatch is visible in one click, and uploading a file you
  downloaded from the website always works as a fallback.
* Both databases have their own terms of use. PepScout fetches on demand, stores nothing
  beyond the temporary files of the current run, and records source, retrieval date and a
  licence note on every row. Check the terms before sharing any downloaded data.
* Requests are sequential with a small delay and a hard cap; this is a polite client, not a
  bulk scraper.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Dict, Iterable, List, Optional, Tuple

USER_AGENT = "PepScout/0.2 (open research tool; Mbarara University of Science and Technology)"
TIMEOUT_S = 30
DBAASP_BASE = "https://dbaasp.org/peptides"
APD_BASE = "https://aps.unmc.edu/assets/sequences/"

APD_FILES: Dict[str, str] = {
    "All natural AMPs (3,306)": "naturalAMPs_APD2024a.fasta",
    "Animal AMPs (2,580)": "animalAMPs_APD2024a.fasta",
    "Amphibian AMPs (1,110)": "amphibianAMPs_APD2024.fasta",
    "Insect AMPs (397)": "insectAMPs_APD2024.fasta",
    "Plant AMPs (268)": "plantAMPs_APD2024.fasta",
    "Bacterial AMPs (410)": "bacteriaAMPs_APD2024.fasta",
    "Human AMPs (154)": "humanAMPs_APD2024.fasta",
}


@dataclass(frozen=True)
class SourceInfo:
    key: str
    title: str
    provides: str
    citation: str
    terms_note: str
    url: str


SOURCES: Dict[str, SourceInfo] = {
    "apd": SourceInfo(
        "apd", "APD3 / APD6 (UNMC)", "Peptide sequences with known activity (FASTA). No MIC values, no inactive peptides.",
        "Wang G, Li X, Wang Z. APD3: the antimicrobial peptide database as a tool for research and education. "
        "Nucleic Acids Res 2016;44:D1087.",
        "UNMC states you may use APD lists for research and education and asks that you cite APD3 or APD6. "
        "No open licence is named; do not redistribute the files.",
        "https://aps.unmc.edu/downloads"),
    "dbaasp": SourceInfo(
        "dbaasp", "DBAASP", "Sequences with measured activities (MIC, units, medium) per target species.",
        "Pirtskhalava M, et al. DBAASP v3: database of antimicrobial/cytotoxic activity and structure of peptides. "
        "Nucleic Acids Res 2021;49:D288.",
        "See the DBAASP Terms and Conditions (dbaasp.org/terms-and-conditions) before sharing downloaded data.",
        "https://dbaasp.org"),
}


class SourceError(RuntimeError):
    """A download problem with a message a user can act on."""


Fetcher = Callable[[str], bytes]


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 - fixed https hosts only
            return resp.read()
    except urllib.error.HTTPError as exc:
        raise SourceError(f"the server answered HTTP {exc.code} for {url}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SourceError(f"could not reach {urllib.parse.urlparse(url).netloc} ({exc}). "
                          "Check the internet connection, or download the file in your browser and use Upload.") from exc


# ------------------------------------------------------------------ APD
def fetch_apd(category: str, fetch: Fetcher = http_get) -> Tuple[str, dict]:
    """FASTA text of one APD list plus a provenance dict."""
    if category not in APD_FILES:
        raise SourceError(f"unknown APD list {category!r}")
    url = APD_BASE + APD_FILES[category]
    text = fetch(url).decode("utf-8", errors="replace")
    if not text.lstrip().startswith(">"):
        raise SourceError("the APD answer did not look like FASTA; the site layout may have changed. Use Upload instead.")
    return text, {"source_db": "APD", "url": url, "retrieval_date": date.today().isoformat(),
                  "licence": "UNMC APD terms: research and education use, cite APD3/APD6"}


# ------------------------------------------------------------------ DBAASP
def _name_of(x) -> str:
    """Text of a field that may be a string or an object such as {'name': ...}."""
    if x is None:
        return ""
    if isinstance(x, str):
        return x.strip()
    if isinstance(x, dict):
        for k in ("name", "value", "label", "title"):
            if isinstance(x.get(k), str):
                return x[k].strip()
    return str(x)


def _pick(d: dict, *names):
    for n in names:
        if n in d and d[n] not in (None, ""):
            return d[n]
    return None


_UNIT_FIX = {"µg/ml": "ug/ml", "μg/ml": "ug/ml", "µm": "uM", "μm": "uM", "mg/l": "ug/ml", "um": "uM"}


def normalise_unit(unit: str) -> str:
    u = (unit or "").strip().lower().replace(" ", "")
    return _UNIT_FIX.get(u, unit.strip() if unit else "")


def _list(obj) -> list:
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for k in ("data", "peptides", "results", "items"):
            if isinstance(obj.get(k), list):
                return obj[k]
    return []


def dbaasp_search_url(species: str, limit: int, offset: int) -> str:
    q = urllib.parse.urlencode({"targetSpecies.value": species, "limit": limit, "offset": offset})
    return f"{DBAASP_BASE}?{q}"


def activities_from_card(card: dict, species_match: Iterable[str]) -> List[dict]:
    """MIC records for the wanted species from one peptide card (field names tolerant, see module doc)."""
    data = card.get("data", card) if isinstance(card, dict) else {}
    acts = _pick(data, "targetActivities", "target_activities") or []
    match = [m.lower() for m in species_match]
    out = []
    for a in acts if isinstance(acts, list) else []:
        if not isinstance(a, dict):
            continue
        species = _name_of(_pick(a, "targetSpecies", "target_species", "species"))
        if match and not any(m in species.lower() for m in match):
            continue
        measure = _name_of(_pick(a, "activityMeasureValue", "activityMeasureGroup", "activityMeasure", "measure"))
        if measure and "mic" not in measure.lower():
            continue  # MBC, IC50, zone of inhibition ... are not MIC
        conc = _pick(a, "concentration", "activity", "value")
        unit = _name_of(_pick(a, "unit", "units"))
        if conc is None or not unit:
            continue
        out.append({
            "organism": species, "strain": _name_of(_pick(a, "strain", "targetStrain")),
            "mic_value": str(conc).strip(), "unit": normalise_unit(unit),
            "assay_medium": _name_of(_pick(a, "medium", "assayMedium")),
        })
    return out


@dataclass
class DbaaspResult:
    rows: List[dict] = field(default_factory=list)   # raw-MIC rows in the dataprep input format
    n_peptides: int = 0
    n_cards_without_match: int = 0
    n_cards_failed: int = 0
    total_available: Optional[int] = None
    notes: List[str] = field(default_factory=list)


_SEQ_OK = re.compile(r"^[A-Za-z]+$")


MAX_CONSECUTIVE_FAILURES = 8        # a dead connection stops the download and keeps what was already read
HARD_CEILING = 200_000              # safety stop for "all available"


def fetch_dbaasp(species: str, max_peptides: Optional[int] = 150, species_match: Optional[Iterable[str]] = None,
                 fetch: Fetcher = http_get, delay_s: float = 0.25, progress: Optional[Callable[[float, str], None]] = None,
                 page_size: int = 50) -> DbaaspResult:
    """Search DBAASP for ``species`` and collect MIC records (one card request per peptide).

    ``max_peptides=None`` means all available. If the connection fails repeatedly the download stops and
    the peptides read so far are kept (the result says how many and why).
    """
    cap = HARD_CEILING if not max_peptides else min(int(max_peptides), HARD_CEILING)
    species_match = list(species_match or [species])
    res = DbaaspResult()
    today = date.today().isoformat()
    listed: List[dict] = []
    offset = 0
    while len(listed) < cap:
        if progress:
            progress(0.0, f"Listing DBAASP entries for {species}: {len(listed):,} found so far")
        try:
            payload = json.loads(fetch(dbaasp_search_url(species, min(page_size, cap - len(listed)), offset)))
        except (SourceError, ValueError) as exc:
            if not listed:
                raise
            res.notes.append(f"the listing stopped early after {len(listed):,} entries ({exc}); the rest was not fetched")
            break
        page = _list(payload)
        if isinstance(payload, dict) and res.total_available is None:
            tc = payload.get("totalCount")
            res.total_available = int(tc) if isinstance(tc, (int, float)) else None
        if not page:
            break
        listed.extend(p for p in page if isinstance(p, dict))
        offset += len(page)
        if res.total_available is not None and offset >= res.total_available:
            break
    listed = listed[:cap]
    if not listed:
        raise SourceError(f"DBAASP returned no peptides for '{species}'. Try another spelling, or use Upload.")
    failures_in_a_row = 0
    for n, item in enumerate(listed):
        pid = _pick(item, "id", "dbaaspId", "peptideId")
        seq = str(_pick(item, "sequence") or "")
        if progress:
            progress((n + 1) / len(listed), f"DBAASP peptide {n + 1} of {len(listed)}")
        card = item
        if "targetActivities" not in item or not seq:
            try:
                card = json.loads(fetch(f"{DBAASP_BASE}/{pid}"))
            except (SourceError, ValueError):
                res.n_cards_failed += 1
                failures_in_a_row += 1
                if failures_in_a_row >= MAX_CONSECUTIVE_FAILURES:
                    res.notes.append(f"the connection failed {failures_in_a_row} times in a row, so the download stopped after "
                                     f"{n + 1:,} of {len(listed):,} peptides; the peptides already read were kept")
                    break
                continue
            failures_in_a_row = 0
            time.sleep(delay_s)
        data = card.get("data", card) if isinstance(card, dict) else {}
        seq = str(_pick(data, "sequence") or seq)
        if not _SEQ_OK.match(seq):
            res.n_cards_failed += 1
            continue
        acts = activities_from_card(card, species_match)
        res.n_peptides += 1
        if not acts:
            res.n_cards_without_match += 1
        unusual = _pick(data, "unusualAminoAcids")
        cyc = str(_pick(data, "complexity", "peptideType") or "").lower()
        for a in acts:
            res.rows.append({
                "sequence": seq, **a, "reference": f"DBAASP:{pid}", "source_db": "DBAASP", "retrieval_date": today,
                "licence": "DBAASP terms and conditions",
                "modifications": "yes" if unusual else "", "cyclic": "yes" if "cyclic" in cyc else "",
            })
    if res.n_cards_failed:
        res.notes.append(f"{res.n_cards_failed} peptide card(s) could not be read and were skipped")
    if not res.rows:
        res.notes.append("no MIC records matched; if this is unexpected run 'Test connection' and send the output to the developer")
    return res


def diagnose_dbaasp(species: str = "Klebsiella pneumoniae", fetch: Fetcher = http_get) -> dict:
    """What the live service returns, in plain keys: the one-click check for the schema assumptions."""
    out: dict = {"search_url": dbaasp_search_url(species, 2, 0)}
    payload = json.loads(fetch(out["search_url"]))
    out["top_level_keys"] = sorted(payload) if isinstance(payload, dict) else f"list of {len(payload)}"
    page = _list(payload)
    out["items_returned"] = len(page)
    if page and isinstance(page[0], dict):
        out["list_item_keys"] = sorted(page[0])
        pid = _pick(page[0], "id", "dbaaspId", "peptideId")
        card = json.loads(fetch(f"{DBAASP_BASE}/{pid}"))
        data = card.get("data", card) if isinstance(card, dict) else {}
        out["card_keys"] = sorted(data) if isinstance(data, dict) else "unexpected"
        acts = _pick(data, "targetActivities", "target_activities") or []
        if acts and isinstance(acts[0], dict):
            out["activity_keys"] = sorted(acts[0])
        out["parsed_mic_records"] = len(activities_from_card(card, [species]))
    return out


# ------------------------------------------------------------------ manual-based selection filters
@dataclass
class ManualFilters:
    """The data rules of manual section 9.2 (cleaning) plus the panel property window (section 8.3).

    Cleaning rules (always applied by ``dataprep.clean_raw``): 20 standard residues only;
    linear, unmodified peptides only; every MIC converted to uM; ranges dropped; one-sided values
    kept only when they settle the label; duplicates -> geometric mean per organism.
    """
    min_length: int = 5
    max_length: int = 100
    exact_mic_only: bool = False
    panel_window_only: bool = False

    def describe(self, cfg) -> List[Tuple[str, str]]:
        f = cfg["filters"]
        rows = [
            ("Residues", "20 standard amino acids only (others dropped and counted)"),
            ("Chemistry", "linear, unmodified, ribosomal L-peptides only (manual 9.2 rule 2)"),
            ("Units", "every MIC converted to micromolar using molecular weight"),
            ("Ranges and '>' values", "ranges dropped; one-sided values kept only when they settle the label"),
            ("Duplicates", "same sequence and organism -> geometric mean, count kept"),
            ("Provenance", "source database, retrieval date and licence kept on every row"),
            ("Target organism", ", ".join(cfg["organism_match"]) or "(any)"),
            ("Active means", f"MIC at or below {cfg['label_cutoff_um']} uM (PROPOSAL until the science lead confirms)"),
            ("Length", f"{self.min_length} to {self.max_length} residues"),
        ]
        if self.panel_window_only:
            rows.append(("Panel window", f"length {f.get('length')}, charge {f.get('charge')}, "
                                         f"hydrophobic fraction {f.get('hydrophobic_fraction')}"))
        return rows


RAW_COLUMNS = ["sequence", "organism", "strain", "mic_value", "unit", "assay_medium", "reference",
               "source_db", "retrieval_date", "licence", "modifications", "cyclic"]


def write_raw_csv(rows: List[dict], path, min_length: int = 0, max_length: int = 10_000) -> int:
    """Write DBAASP rows in the dataprep raw format, applying the length window. Returns rows written."""
    import csv
    n = 0
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=RAW_COLUMNS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            if min_length <= len(r.get("sequence", "")) <= max_length:
                w.writerow({c: r.get(c, "") for c in RAW_COLUMNS})
                n += 1
    return n
