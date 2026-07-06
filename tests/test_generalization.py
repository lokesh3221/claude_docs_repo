"""Unit tests for platform generalization utilities."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEMO_FULL = ROOT / "customers" / "demo-full"


def test_demo_full_taxonomy_yaml_loads():
    path = DEMO_FULL / "taxonomy.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    services = data["services"]
    assert "Login" in services
    assert len(services) >= 4


def test_demo_minimal_taxonomy_minimal():
    path = ROOT / "customers" / "demo-minimal" / "taxonomy.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert "General" in data["services"]
    assert "Billing" in data["services"]


def test_template_render():
    import sys

    layer_path = ROOT / "backend" / "lambdas" / "layers" / "shared_utils" / "python"
    sys.path.insert(0, str(layer_path))
    from template_utils import render_template

    out = render_template("Hello {{ brand }}!", {"brand": "DemoBrand"})
    assert out == "Hello DemoBrand!"


def test_external_crm_field_map_has_bindings():
    path = DEMO_FULL / "crm" / "external_crm_field_map.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["field_map"]["mobile"]
    assert data["dynamic_bindings"]["service_type"] == "arg.service_type"


def test_demo_full_orders_seed_data():
    path = DEMO_FULL / "seed_data" / "orders.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data["orders"]) >= 2


def test_demo_full_profiles_seed_data():
    path = DEMO_FULL / "seed_data" / "profiles.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["profiles"]
    assert data["default"]
