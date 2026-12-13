"""Accept only the intended failed assertion, not a broken build or browser."""
import json
from pathlib import Path

target = Path("target")
features = json.loads((target / "cucumber.json").read_text())
scenarios = [
    element for feature in features for element in feature.get("elements", [])
    if element.get("type") == "scenario"
]
assert len(scenarios) == 1, f"Expected one seeded scenario, got {len(scenarios)}"
scenario = scenarios[0]
assert scenario["name"].startswith("REG-01"), scenario["name"]
steps = scenario["steps"]
failed = [step for step in steps if step["result"]["status"] == "failed"]
assert len(failed) == 1, "Expected exactly one failed assertion"
assert "INJECTED EXPECTATION" in failed[0]["result"].get("error_message", "")
assert "Registered" in failed[0]["result"].get("error_message", "")
assert all(step["result"]["status"] == "passed" for step in steps[:-1])
assert failed[0] is steps[-1]
screenshots = list((target / "screenshots").glob("REG-01*.png"))
assert screenshots and all(p.stat().st_size > 0 for p in screenshots)
assert any((target / "allure-results").glob("*-result.json")), "Missing Allure results"
print("Controlled assertion failed as intended; screenshot and Allure evidence verified.")
