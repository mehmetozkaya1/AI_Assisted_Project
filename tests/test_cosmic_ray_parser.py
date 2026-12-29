import json

from mutant2edge.mutation.cosmic_ray import parse_dump, parse_dump_line, surviving


def _line(job_id, operator, test_outcome="survived", worker="normal", with_result=True):
    work_item = {"job_id": job_id, "mutations": [{
        "module_path": "calendar_utils.py", "operator_name": operator, "occurrence": 0,
        "start_pos": [5, 43], "end_pos": [5, 44], "operator_args": {},
        "definition_name": "is_valid_day"}]}
    result = {
        "worker_outcome": worker, "output": "2 passed", "test_outcome": test_outcome,
        "diff": "--- mutation diff ---\n--- a/calendar_utils.py\n+++ b/calendar_utils.py\n"
                "-    return x - 1\n+    return x + 1",
    } if with_result else None
    return json.dumps([work_item, result])


def test_parses_fields_and_strips_diff_header():
    m = parse_dump_line(_line("20cfad0a6e4144308639faa66fbc4b75",
                              "core/ReplaceBinaryOperator_Sub_Add"))
    assert m.mutant_id == "m_20cfad0a"
    assert m.operator == "core/ReplaceBinaryOperator_Sub_Add"
    assert (m.line, m.col) == (5, 43)
    assert m.function == "is_valid_day"
    assert m.status == "survived"
    assert m.diff.startswith("--- a/calendar_utils.py")


def test_status_mapping():
    assert parse_dump_line(_line("a" * 32, "op", "killed")).status == "killed"
    assert parse_dump_line(_line("b" * 32, "op", worker="timeout")).status == "timeout"
    assert parse_dump_line(_line("c" * 32, "op", worker="exception")).status == "error"
    assert parse_dump_line(_line("d" * 32, "op", with_result=False)).status == "pending"


def test_parse_dump_skips_blank_lines_and_filters_survivors():
    text = "\n".join([_line("a" * 32, "op", "killed"), "", _line("b" * 32, "op")])
    mutants = parse_dump(text)
    assert len(mutants) == 2
    assert [m.mutant_id for m in surviving(mutants)] == ["m_bbbbbbbb"]