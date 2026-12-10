import pytest

from pepscout import datasets as ds


def _w(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_sniff_kinds(tmp_path):
    assert ds.sniff(_w(tmp_path, "a.csv", "id,sequence\na,KKLL\n")).kind == "peptides"
    assert ds.sniff(_w(tmp_path, "b.csv", "Sequence;Active\nKKLL;1\n")).kind == "labelled"
    raw = "sequence,organism,mic_value,unit\nKKLLKK,Klebsiella pneumoniae,8,uM\n"
    assert ds.sniff(_w(tmp_path, "c.tsv", raw.replace(",", "\t"))).kind == "raw_mic"
    assert ds.sniff(_w(tmp_path, "d.fa", ">a\nKKLL\n")).kind == "fasta"
    s = ds.sniff(_w(tmp_path, "e.csv", "foo,bar\n1,2\n"))
    assert s.kind == "unknown" and "sequence" in s.message


def test_binary_and_missing_are_friendly(tmp_path):
    p = tmp_path / "x.xlsx"
    p.write_bytes(b"PK\x03\x04\x00\x00" + b"\x00" * 50)
    with pytest.raises(ds.UploadError, match="CSV"):
        ds.sniff(p)
    with pytest.raises(ds.UploadError):
        ds.sniff(tmp_path / "nope.csv")


def test_size_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "MAX_BYTES", 10)
    with pytest.raises(ds.UploadError, match="limit"):
        ds.read_table(_w(tmp_path, "big.csv", "sequence\n" + "K" * 50))


def test_peptides_from_table_explains_every_drop(tmp_path):
    p = _w(tmp_path, "p.csv", "name,peptide\na,KKLLKK\nb,\nc,KKXLL\nd,KK LL 12\na,GGSS\n")
    res = ds.peptides_from_table(p)
    ids = [r.id for r in res.records]
    assert ids == ["a", "d", "a_2"] and res.records[1].sequence == "KKLL"
    msgs = " | ".join(str(i) for i in res.issues)
    assert "empty sequence" in msgs and "non-standard residue(s) X" in msgs


def test_labelled_drops_conflicts_and_duplicates(tmp_path):
    p = _w(tmp_path, "l.csv", "sequence,label\nKKLL,1\nKKLL,1\nGGSS,0\nGGSS,1\nRRWW,maybe\nAAAA,yes\n")
    rows, notes = ds.labelled_from_table(p)
    assert sorted((s, y) for _, s, y in rows) == [("AAAA", 1), ("KKLL", 1)]
    text = " ".join(notes)
    assert "conflicting" in text and "duplicate" in text and "not recognised" in text
    assert ds.summarize_labels(rows) == {"active": 2, "inactive": 0}
