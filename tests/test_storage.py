from storage import Progress, load_high_score, save_high_score


def test_empty_when_no_file(tmp_path):
    p = Progress(tmp_path / "progress.json")
    assert p.completed(0) == set()


def test_progress_survives_reload(tmp_path):
    path = tmp_path / "progress.json"
    p = Progress(path)
    p.mark_complete(0, 0)
    p.mark_complete(3, 0)
    p.mark_complete(2, 1)

    reloaded = Progress(path)
    assert reloaded.completed(0) == {0, 3}
    assert reloaded.completed(1) == {2}
    assert reloaded.completed(2) == set()
    assert reloaded.is_complete(2, 1)
    assert not reloaded.is_complete(2, 0)


def test_corrupt_file_starts_fresh(tmp_path):
    path = tmp_path / "progress.json"
    path.write_text("{not json")
    p = Progress(path)
    assert p.completed(0) == set()
    p.mark_complete(1, 0)
    assert Progress(path).completed(0) == {1}


def test_high_score_only_increases(tmp_path):
    path = tmp_path / "scores.json"
    assert load_high_score("Beginner", path) == 0
    assert save_high_score("Beginner", 500, path) == 500
    assert save_high_score("Beginner", 200, path) == 500
    assert save_high_score("Advanced", 50, path) == 50
    assert load_high_score("Beginner", path) == 500


def test_corrupt_scores_file_reads_as_zero(tmp_path):
    path = tmp_path / "scores.json"
    path.write_text("[1, 2")
    assert load_high_score("Beginner", path) == 0


def test_hands_tracked_separately(tmp_path):
    path = tmp_path / "progress.json"
    p = Progress(path)
    p.mark_complete(4, 1, "left")
    reloaded = Progress(path)
    assert reloaded.is_complete(4, 1, "left")
    assert not reloaded.is_complete(4, 1, "right")
    assert reloaded.completed(1, "right") == set()


def test_pre_hands_progress_loads_as_right_hand(tmp_path):
    path = tmp_path / "progress.json"
    path.write_text('{"chord_levels": {"0": [0, 1], "1": [0], "2": [0]}}')
    p = Progress(path)
    assert p.completed(0, "right") == {0, 1}
    assert p.completed(1, "right") == {0}
    assert p.completed(2, "right") == {0}
    assert p.completed(0, "left") == set()
    p.mark_complete(0, 0, "left")   # re-saves in the new format without losing anything
    reloaded = Progress(path)
    assert reloaded.completed(0, "right") == {0, 1}
    assert reloaded.completed(0, "left") == {0}


def test_data_dir_on_android_uses_private_storage(tmp_path, monkeypatch):
    from storage._json import data_dir
    monkeypatch.setenv("ANDROID_ARGUMENT", str(tmp_path / "app"))
    monkeypatch.setenv("ANDROID_PRIVATE", str(tmp_path / "files"))
    assert data_dir() == tmp_path / "files"
    assert (tmp_path / "files").is_dir()


def test_data_dir_on_desktop_is_project_root(monkeypatch):
    from pathlib import Path
    from storage._json import data_dir
    monkeypatch.delenv("ANDROID_ARGUMENT", raising=False)
    assert data_dir() == Path(__file__).resolve().parent.parent
