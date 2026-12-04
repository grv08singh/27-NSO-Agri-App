"""Ordered list of the workspace modules; the left pane and page routing are built from it.

Adding a module = create its package (service.py + page.py) and add one ModuleSpec line here.
A module with sub-modules is a heading (page=None) followed by specs whose `parent` is its key; clicking the
heading opens its first sub-module.
"""
from __future__ import annotations

from dataclasses import dataclass

from krishi_soft.modules.m02_import_schedules.page import ImportSchedulesPage
from krishi_soft.modules.m03_control_register.page import ControlRegisterPage
from krishi_soft.modules.m04_nr.page import NRPage
from krishi_soft.modules.m05_view_edit.page import ViewEditPage
from krishi_soft.modules.m06_estimates.page_validation import ValidationPage
from krishi_soft.modules.m06_estimates.page_confidential import ConfidentialPage
from krishi_soft.modules.m06_estimates.page_info import InformationPage
from krishi_soft.modules.m06_estimates.page_prepare import PreparePage
from krishi_soft.modules.m06_estimates.page_ttest import TTestPage
from krishi_soft.modules.m07_status_report.page_rc7 import RC7Page
from krishi_soft.modules.m07_status_report.page_reports import AnnexuresPage, ChartsPage, TablesPage


@dataclass(frozen=True)
class ModuleSpec:
    key: str                         # "2" ... "7"; sub-modules "6.1" ...
    title: str
    page: type | None                # None: heading of a module with sub-modules
    parent: str | None = None


MODULES = [
    ModuleSpec("2", "Import Schedules", ImportSchedulesPage),
    ModuleSpec("3", "Control Register", ControlRegisterPage),
    ModuleSpec("4", "Generate NR", NRPage),
    ModuleSpec("5", "View and Edit Schedules", ViewEditPage),
    ModuleSpec("6", "Crop Estimates", None),
    ModuleSpec("6.1", "Validate Schedules", ValidationPage, parent="6"),      # owner, 2026-12-04, F49
    ModuleSpec("6.2", "Prepare Estimate", PreparePage, parent="6"),
    ModuleSpec("6.3", "Information Accompanying", InformationPage, parent="6"),
    ModuleSpec("6.4", "T-test", TTestPage, parent="6"),
    ModuleSpec("6.5", "Confidential Sheet", ConfidentialPage, parent="6"),
    ModuleSpec("7", "Status Report", None),
    ModuleSpec("7.1", "RC7 Preparation", RC7Page, parent="7"),
    ModuleSpec("7.2", "Tables", TablesPage, parent="7"),
    ModuleSpec("7.3", "Annexures", AnnexuresPage, parent="7"),
    ModuleSpec("7.4", "Charts", ChartsPage, parent="7"),
]


def spec(key) -> ModuleSpec:
    """The spec to open for a key (int or str); a heading resolves to its first sub-module."""
    key = str(key)
    s = next(m for m in MODULES if m.key == key)
    if s.page is None:
        s = next(m for m in MODULES if m.parent == key)
    return s
