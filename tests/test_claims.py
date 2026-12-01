"""The prose guard. Every check is proved by injecting the failure it catches."""

import json
import shutil
from pathlib import Path

import pytest

from seventypercent import claims

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def repo(tmp_path):
    for rel in claims.SCANNED:
        src = ROOT / rel
        if src.exists():
            dst = tmp_path / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
    shutil.copytree(ROOT / "results", tmp_path / "results")
    return tmp_path


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text, f"{old!r} not in {path.name}; the fixture is stale"
    path.write_text(text.replace(old, new))


def _set(repo: Path, track: str, key: str, value) -> None:
    path = repo / "results" / f"{track}.json"
    d = json.loads(path.read_text())
    d["values"][key] = value
    path.write_text(json.dumps(d))


def test_the_live_repository_passes(repo):
    r = claims.check(repo)
    assert r.ok, r.render()
    assert len(r.files_checked) == len(claims.SCANNED)


def test_a_changed_figure_in_the_prose_is_caught(repo):
    _edit(repo / "FINDINGS.md", "1.14 [1.03, 1.27]", "1.24 [1.13, 1.37]")
    assert any("Polymarket slope" in d for d in claims.check(repo).drift)


def test_a_moved_result_is_caught_when_the_prose_is_untouched(repo):
    _set(repo, "experts", "clean_diff_ci_high", -0.002)
    assert any("cleaned expert gap CI" in d for d in claims.check(repo).drift)


def test_a_missing_results_file_is_caught(repo):
    (repo / "results" / "venues.json").unlink()
    assert any("results missing" in d for d in claims.check(repo).drift)


def test_a_deleted_caveat_is_caught(repo):
    _edit(repo / "FINDINGS.md", "upper bound on the superforecasters' edge", "measure of the edge")
    assert claims.check(repo).missing_caveats


def test_a_deleted_falsification_criterion_is_caught(repo):
    p = repo / "FINDINGS.md"
    p.write_text(p.read_text().replace("Falsified if:", "Next:"))
    assert claims.check(repo).missing_caveats


@pytest.mark.parametrize("sentence", [
    "In short, superforecasters beat the market.",
    "Polymarket is perfectly calibrated.",
    "Play money is less accurate.",
    "This repository is the first to show it.",
    "A risk-free strategy follows.",
])
def test_overclaims_are_caught(repo, sentence):
    (repo / "README.md").write_text((repo / "README.md").read_text() + "\n" + sentence + "\n")
    assert claims.check(repo).overclaims


def test_an_overclaim_inside_a_blockquote_is_allowed(repo):
    (repo / "README.md").write_text((repo / "README.md").read_text() + "\n> Withdrawn: superforecasters beat the market.\n")
    assert claims.check(repo).ok


def test_placeholders_are_caught_even_in_a_blockquote(repo):
    (repo / "README.md").write_text((repo / "README.md").read_text() + "\n> TODO\n")
    assert claims.check(repo).overclaims


def test_a_synthetic_result_in_findings_is_caught(repo):
    sim = json.loads((repo / "results" / "twap_simulation.json").read_text())["values"]["sim_b_twap"]
    (repo / "FINDINGS.md").write_text((repo / "FINDINGS.md").read_text() + f"\nAveraging gives b = {sim:.2f}.\n")
    assert claims.check(repo).not_citable


def test_citing_a_synthetic_track_as_a_figure_is_caught(repo):
    d = json.loads((repo / "results" / "longshot.json").read_text())
    d["provenance"] = "synthetic"
    (repo / "results" / "longshot.json").write_text(json.dumps(d))
    assert claims.check(repo).not_citable
