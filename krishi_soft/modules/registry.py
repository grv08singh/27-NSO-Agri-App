"""Ordered list of the workspace modules; the left pane and page routing are built from it.

Adding a module = create its package (service.py + page.py) and add one ModuleSpec line here.
"""
from __future__ import annotations

from dataclasses import dataclass

from krishi_soft.modules.m02_import_schedules.page import ImportSchedulesPage
from krishi_soft.modules.m03_control_register.page import ControlRegisterPage
from krishi_soft.modules.m04_nr.page import NRPage
from krishi_soft.modules.m05_view_edit.page import ViewEditPage
from krishi_soft.modules.m06_validation.page import ValidationPage
from krishi_soft.modules.placeholder_page import placeholder


@dataclass(frozen=True)
class ModuleSpec:
    number: int
    title: str
    page: type


MODULES = [
    ModuleSpec(2, "Import Schedules", ImportSchedulesPage),
    ModuleSpec(3, "Control Register", ControlRegisterPage),
    ModuleSpec(4, "Generate NR", NRPage),
    ModuleSpec(5, "View and Edit Schedules", ViewEditPage),
    ModuleSpec(6, "Validate Schedules", ValidationPage),
    ModuleSpec(7, "Estimate Preparation", placeholder("Estimate Preparation", 7)),
    ModuleSpec(8, "Aggregation", placeholder("Aggregation", 8)),
    ModuleSpec(9, "Module 9", placeholder("Module 9", 9)),
]
