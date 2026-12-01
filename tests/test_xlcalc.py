"""core/xlcalc.py: the formula semantics the report workbooks rely on."""
import numpy as np

from krishi_soft.core.xlcalc import ArraySheet, Book, Engine, FormulaSheet


def run(cells: dict, data=None):
    sheets = {"S": FormulaSheet("W", "S", cells)}
    if data is not None:
        sheets["D"] = ArraySheet({c: np.array([None] + col, dtype=object) for c, col in data.items()})
    eng = Engine({"W": Book("W", sheets, {"1": "X"}), "X": Book("X", {"T": FormulaSheet("X", "T", {(1, 1): 7.0})})})
    return lambda r, c: eng.value("W", "S", r, c)


def test_operators_text_and_blanks():
    v = run({(1, 1): 3.0, (1, 2): "", (2, 1): "=A1*2+-1^2", (2, 2): '="x"&A1&B1&C1', (3, 1): "=C9+1",
             (3, 2): "=C9", (4, 1): '=A1>"a"', (4, 2): '=B1=""', (5, 1): "=10/4%", (5, 2): "=[1]T!A1*2"})
    assert v(2, 1) == 7.0                     # -1^2 = 1 in Excel
    assert v(2, 2) == "x3"                    # blank and "" join as nothing
    assert v(3, 1) == 1.0 and v(3, 2) == 0.0  # a blank cell is 0; a formula showing a blank shows 0
    assert v(4, 1) is False                   # numbers sort before text
    assert v(4, 2) is True
    assert v(5, 1) == 250.0
    assert v(5, 2) == 14.0                    # [1] -> book X through the link table


def test_if_is_lazy_and_errors_propagate():
    v = run({(1, 1): "=1/0", (1, 2): "=IF(1=1,2,1/0)", (2, 1): "=A1+1", (2, 2): "=IF(A1=1,1,2)",
             (3, 1): '=IF(2>1,"yes")', (3, 2): "=IF(2<1,1)", (4, 1): "=IFERROR(1/0,5)"})
    assert v(1, 1) == "#DIV/0!" and v(2, 1) == "#DIV/0!" and v(2, 2) == "#DIV/0!"
    assert v(1, 2) == 2.0
    assert v(3, 1) == "yes" and v(3, 2) is False
    assert v(4, 1) == 5.0


def test_criteria_functions():
    data = {1: [1, 1, 2, 2, 0, None], 2: [3, 4, 5, 7, 0, None], 3: ["a", "B", "", "a", 0, None]}
    v = run({(1, 1): '=COUNTIFS(D!A1:A6,1,D!B1:B6,"<>3")', (1, 2): "=AVERAGEIFS(D!B1:B6,D!A1:A6,2)",
             (2, 1): '=SUMIFS(D!B1:B6,D!C1:C6,"a")', (2, 2): "=AVERAGEIFS(D!B1:B6,D!A1:A6,9)",
             (3, 1): '=COUNTIFS(D!A1:A6,">=1")', (3, 2): '=COUNTIFS(D!B1:B6,"<>3",D!A1:A6,0)'}, data)
    assert v(1, 1) == 1.0
    assert v(1, 2) == 6.0
    assert v(2, 1) == 10.0                    # text criteria ignore case: "a" matches rows 1 and 4
    assert v(2, 2) == "#DIV/0!"
    assert v(3, 1) == 4.0
    assert v(3, 2) == 1.0                     # the 0 row; the blank row is not 0 for criterion 0


def test_aggregates_round_and_text_functions():
    v = run({(1, 1): 2.0, (1, 2): "", (1, 3): 4.0, (2, 1): "=SUM(A1:C1)", (2, 2): "=MAX(A1,B1,C1)",
             (2, 3): "=STDEV(A1:C1)", (3, 1): "=ROUND(2.345,2)", (3, 2): "=ROUND(-2.5,0)",
             (3, 3): "=FIXED(1234567.891,1)", (4, 1): '=CONCATENATE(LEFT("2024-25",4)-1,"-",RIGHT("2024-25",2)-1)',
             (4, 2): "=VAR(A1:C1)", (4, 3): "=AND(A1,C1)", (5, 1): "=OR(B1=1,,FALSE)"})
    assert v(2, 1) == 6.0 and v(2, 2) == 4.0          # text in references is skipped
    assert abs(v(2, 3) - 2 ** 0.5) < 1e-12 and v(4, 2) == 2.0
    assert v(3, 1) == 2.35 and v(3, 2) == -3.0        # half away from zero
    assert v(3, 3) == "1,234,567.9"
    assert v(4, 1) == "2023-24"
    assert v(4, 3) is True and v(5, 1) is False
