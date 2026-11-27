"""RunReport: what a module run did (summary tables + error/warning lines), shown on screen and saved."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from krishi_soft.core import paths
from krishi_soft.core.csv_store import write_csv_atomic

ERROR, WARNING = "ERROR", "WARNING"


@dataclass
class RunReport:
    title: str
    summary: dict[str, pd.DataFrame] = field(default_factory=dict)   # caption -> table
    issues: list[dict] = field(default_factory=list)                  # LEVEL, ERROR + context columns
    messages: list[str] = field(default_factory=list)
    saved_to: Path | None = None

    def error(self, text: str, **context) -> None:
        self.issues.append({"LEVEL": ERROR, **context, "ERROR": text})

    def warning(self, text: str, **context) -> None:
        self.issues.append({"LEVEL": WARNING, **context, "ERROR": text})

    @property
    def has_errors(self) -> bool:
        return any(i["LEVEL"] == ERROR for i in self.issues)

    def issues_frame(self) -> pd.DataFrame:
        if not self.issues:
            return pd.DataFrame(columns=["LEVEL", "ERROR"])
        df = pd.DataFrame(self.issues).fillna("")
        return df[["LEVEL", "ERROR"] + [c for c in df.columns if c not in ("LEVEL", "ERROR")]]

    def save_issues(self, name: str) -> Path | None:
        """Save issues to run_reports/<timestamp>_<name>.csv (only if there are any)."""
        if not self.issues:
            return None
        path = paths.run_reports_dir() / f"{datetime.now():%Y-%m-%d_%H%M%S}_{name}.csv"
        self.saved_to = write_csv_atomic(self.issues_frame(), path)
        return self.saved_to
