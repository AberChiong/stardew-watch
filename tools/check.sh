#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# test_parse 在导入时读取本地数据。其余模块只排除确实需要图鉴的用例。
python3 - <<'PY'
import pathlib
import sys
import unittest

tests = pathlib.Path("dashboard/tests")
sys.path.insert(0, str(tests.resolve()))
loader = unittest.defaultTestLoader
suite = unittest.TestSuite()
local_only = {
    "test_storage_v3.StorageV3Test.test_two_level_groups_and_wiki_catname",
    "test_wiki_and_progress.SaveProgressTest.test_api_wiki_progress_and_static_img_security",
    "test_wiki_and_progress.WikiDataIntegrityTest.test_wiki_json_and_calendar_guides",
}

def collect(group):
    for test in group:
        if isinstance(test, unittest.TestSuite):
            collect(test)
        elif test.id() not in local_only:
            suite.addTest(test)

for path in sorted(tests.glob("test_*.py")):
    if path.stem != "test_parse":
        collect(loader.loadTestsFromName(path.stem))
sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())
PY

for file in dashboard/static/*.js; do node --check "$file"; done
for file in deploy/*.sh tools/*.sh; do bash -n "$file"; done
for file in supervisor/*.sh; do sh -n "$file"; done
python3 -m py_compile dashboard/*.py dashboard/{tests,tools}/*.py secretary/*.py supervisor/*.py tools/wiki-scraper/*.py
python3 - <<'PY'
from pathlib import Path
import yaml

for directory in (Path("deploy"), Path(".github/workflows")):
    for path in directory.iterdir():
        if path.suffix in (".yaml", ".yml"):
            list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
PY
