"""core/done_log.py: the fingerprint of a step's inputs and when a crop counts as done (README §8 F47)."""
import pandas as pd
from openpyxl import Workbook

from krishi_soft.core import done_log


def test_signature_ignores_order_and_write_times():
    a = pd.DataFrame({"UID": ["1", "2"], "QTYP": ["10", "20"], "TIMESTAMP": ["t1", "t2"]})
    b = pd.DataFrame({"TIMESTAMP": ["x", "y"], "QTYP": ["20 ", "10"], "UID": ["2", "1"]})   # other order, times
    assert done_log.signature(a) == done_log.signature(b)
    assert done_log.signature(a) != done_log.signature(a.assign(QTYP=["10", "21"]))          # a changed value
    assert done_log.signature(a) != done_log.signature(a.iloc[:1])                            # a row removed
    assert done_log.signature(a, a) != done_log.signature(a)


def test_done_needs_same_inputs_and_the_output(sandbox):
    folder = sandbox / "artifacts" / "x"
    folder.mkdir()
    log = folder / "done_log.csv"
    book = folder / "03_KHARIF_JOWAR.xlsx"
    wb = Workbook()
    wb.active.title = "IA"
    wb.save(book)
    done_log.record(log, "6.3", "1", "1,2", {"03": "sig03", "05": "sig05"}, book, ["IA"])
    assert done_log.done(log, "6.3", "1", "1,2", {"03": "sig03", "05": "other"}) == {"03"}    # 05: inputs changed
    assert done_log.done(log, "6.3", "1", "1", {"03": "sig03"}) == set()                      # other samples
    assert done_log.done(log, "6.4", "1", "1,2", {"03": "sig03"}) == set()                    # other step
    assert done_log.sheet_names(book) == {"IA"}
    done_log.record(log, "6.3", "1", "1,2", {"03": "sig03"}, book, ["IA", "T-test Pooled"])
    assert done_log.done(log, "6.3", "1", "1,2", {"03": "sig03"}) == set()                    # a sheet missing
    done_log.record(log, "6.3", "1", "1,2", {"03": "sig03"}, book, ["IA"])
    assert len(pd.read_csv(log, dtype=str)) == 2                                               # one row per key
    book.unlink()
    assert done_log.done(log, "6.3", "1", "1,2", {"03": "sig03"}) == set()                    # output deleted
    done_log.record(log, "6", "1", "1", {"14": "s"})
    done_log.forget(log, "6", "1", "1", ["14"])
    assert done_log.done(log, "6", "1", "1", {"14": "s"}) == set()
