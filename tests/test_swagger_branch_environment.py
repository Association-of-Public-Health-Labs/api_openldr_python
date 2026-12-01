"""Deployment selection from real Git metadata and explicit environment values."""
import pytest

from tools.check_api_contract import create_contract_app
from utilities import swagger


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in ("OPENLDR_ENV", "SWAGGER_HOST", "SWAGGER_SCHEMES"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("branch,host,schemes", [
    ("izi", "localhost:5000", ["http", "https"]),
    ("dev", "dev.openldr.org.mz", ["https", "http"]),
    ("master", "api.openldr.org.mz", ["https", "http"]),
    ("main", "api.openldr.org.mz", ["https", "http"]),
    ("production", "api.openldr.org.mz", ["https", "http"]),
    ("prod", "api.openldr.org.mz", ["https", "http"]),
    ("fix/example", "localhost:5000", ["http", "https"]),
    ("dev-feature", "localhost:5000", ["http", "https"]),
    (None, "localhost:5000", ["http", "https"]),
])
def test_branch_defaults_match_requested_deployment(monkeypatch, branch, host, schemes):
    monkeypatch.setattr(swagger, "_current_git_branch", lambda: branch)
    template = swagger.build_swagger_template({})
    assert template["host"] == host and template["schemes"] == schemes
    assert template["basePath"] == "/"


@pytest.mark.parametrize("profile,host", [("izi", "localhost:5000"), ("dev", "dev.openldr.org.mz"),
                                          ("prod", "api.openldr.org.mz"), ("production", "api.openldr.org.mz")])
def test_explicit_profile_works_without_git_and_wins_over_branch(monkeypatch, profile, host):
    monkeypatch.setattr(swagger, "_current_git_branch", lambda: pytest.fail("Explicit profile must not read Git"))
    assert swagger.build_swagger_template({"OPENLDR_ENV": profile})["host"] == host


def test_individual_overrides_win_without_changing_profile_defaults(monkeypatch):
    monkeypatch.setattr(swagger, "_current_git_branch", lambda: "dev")
    custom = swagger.build_swagger_template({"SWAGGER_HOST": "tunnel.example.test", "SWAGGER_SCHEMES": "https"})
    assert custom["host"] == "tunnel.example.test" and custom["schemes"] == ["https"]
    host_only = swagger.build_swagger_template({"SWAGGER_HOST": "another.example.test"})
    assert host_only["schemes"] == ["https", "http"]
    assert swagger.build_swagger_template({"SWAGGER_HOST": " ", "SWAGGER_SCHEMES": ""})["host"] == "dev.openldr.org.mz"


def test_invalid_profile_is_rejected_without_echoing_its_value():
    with pytest.raises(ValueError) as error:
        swagger.build_swagger_template({"OPENLDR_ENV": "synthetic-private-value"})
    assert "OPENLDR_ENV" in str(error.value) and "synthetic-private-value" not in str(error.value)


@pytest.mark.parametrize("branch,host,schemes", [
    ("izi", "localhost:5000", ["http", "https"]),
    ("dev", "dev.openldr.org.mz", ["https", "http"]),
    ("master", "api.openldr.org.mz", ["https", "http"]),
])
def test_swagger_http_exposes_selected_branch(monkeypatch, branch, host, schemes):
    monkeypatch.setattr(swagger, "_current_git_branch", lambda: branch)
    client = create_contract_app().test_client()
    response = client.get("/apispec_1.json")
    assert response.status_code == client.get("/apidocs/").status_code == 200
    spec = response.get_json()
    assert spec["host"] == host and spec["schemes"] == schemes


def test_reader_uses_normal_checkout_head_and_observes_branch_changes(tmp_path):
    metadata = tmp_path / ".git"
    metadata.mkdir()
    head = metadata / "HEAD"
    head.write_text("ref: refs/heads/izi\n", encoding="utf-8")
    assert swagger._current_git_branch(tmp_path) == "izi"
    head.write_text("ref: refs/heads/dev\n", encoding="utf-8")
    assert swagger._current_git_branch(tmp_path) == "dev"


@pytest.mark.parametrize("relative", [True, False])
def test_reader_handles_linked_worktree_metadata(tmp_path, relative):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    metadata = tmp_path / "metadata"
    metadata.mkdir()
    (metadata / "HEAD").write_text("ref: refs/heads/master\n", encoding="utf-8")
    destination = "../metadata" if relative else str(metadata)
    (checkout / ".git").write_text("gitdir: " + destination + "\n", encoding="utf-8")
    assert swagger._current_git_branch(checkout) == "master"


@pytest.mark.parametrize("state", ["missing", "detached", "invalid-marker", "invalid-encoding", "missing-head"])
def test_reader_returns_no_branch_for_unavailable_metadata(tmp_path, state):
    if state == "invalid-marker":
        (tmp_path / ".git").write_text("not a gitdir", encoding="utf-8")
    elif state != "missing":
        metadata = tmp_path / ".git"
        metadata.mkdir()
        if state == "detached":
            (metadata / "HEAD").write_text("a" * 40, encoding="utf-8")
        elif state == "invalid-encoding":
            (metadata / "HEAD").write_bytes(b"\xff\xfe")
    assert swagger._current_git_branch(tmp_path) is None
