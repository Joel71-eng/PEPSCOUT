import pytest

from pepscout import seqio


def test_plain_text_with_and_without_ids():
    r = seqio.parse_text("GIGKFLHSAKKFGKAFVGEIMNS\nmine,KWKLFKKIEKVG")
    assert [x.id for x in r.records] == ["pep001", "mine"]
    assert r.n_rejected == 0


def test_pasted_numbering_and_spaces_are_stripped():
    r = seqio.parse_text("1 GIGKF LHSAK 11\n")
    assert r.records[0].sequence == "GIGKFLHSAK"


def test_bad_lines_are_reported_with_line_numbers_and_batch_continues():
    text = "good1,GIGKFLHSAK\nbad,AXXK\n,\nlong,{}\ngood2,KWKLFKKIEKVG\n".format("A" * 150)
    r = seqio.parse_text(text, max_length=100)
    assert [x.id for x in r.records] == ["good1", "good2"]
    errors = [i for i in r.issues if i.level == "error"]
    assert {i.line for i in errors} == {2, 3, 4}
    assert any("non-standard" in i.message for i in errors)
    assert any("not whole proteins" in i.message for i in errors)


def test_duplicate_ids_rejected():
    r = seqio.parse_text("a,GIGKFLHSAK\na,KKKKLLLLAA")
    assert len(r.records) == 1
    assert any("duplicate" in i.message for i in r.issues)


def test_blank_lines_only_warn_between_peptides():
    r = seqio.parse_text("\n\nGIGKFLHSAK\n\nKWKLFKKIEKVG\n\n")
    assert len(r.records) == 2
    warnings = [i for i in r.issues if i.level == "warning"]
    assert [w.line for w in warnings] == [4]  # only the interior blank line


def test_empty_input_does_not_crash():
    r = seqio.parse_text("")
    assert r.records == []


def test_fasta_multiline_and_missing_header():
    text = "orphan\n>p1 description\nGIGKF\nLHSAK\n>p2\nKWKLFKKIEKVG\n"
    r = seqio.parse_text(text, fmt="fasta")
    assert [x.sequence for x in r.records] == ["GIGKFLHSAK", "KWKLFKKIEKVG"]
    assert [x.id for x in r.records] == ["p1", "p2"]
    assert any("before any" in i.message for i in r.issues)


def test_csv_columns_case_insensitive_and_bom():
    text = "﻿ID,Sequence,Cyclic,Role\nx,GIGKFLHSAK,yes,reference\n"
    r = seqio.parse_text(text)
    rec = r.records[0]
    assert rec.id == "x" and rec.cyclic is True and rec.role == "reference"


def test_csv_without_sequence_column_is_an_error_not_a_crash():
    r = seqio.parse_csv_text("id,peptide\na,GIGK\n")
    assert r.records == [] and r.n_rejected == 1


def test_auto_detects_formats():
    assert seqio.parse_text(">a\nGIGKFLHSAK").records[0].id == "a"
    assert seqio.parse_text("id,sequence\na,GIGKFLHSAK").records[0].id == "a"


def test_unknown_format_raises():
    with pytest.raises(ValueError):
        seqio.parse_text("A", fmt="xml")


def test_read_file_and_reference_fasta(tmp_path):
    p = tmp_path / "in.csv"
    p.write_text("id,sequence\na,GIGKFLHSAK\n", encoding="utf-8")
    assert seqio.read_file(p).records[0].id == "a"
    ref = tmp_path / "ref.fa"
    ref.write_text(">h1 human\nMKTAYIAKQR\nQISFVK\n>h2\nXXAAUU\n", encoding="utf-8")
    seqs = seqio.read_fasta_sequences(ref)
    assert seqs == {"h1": "MKTAYIAKQRQISFVK", "h2": "XXAAUU"}
