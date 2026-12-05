"""Path-containment tests for LocalStorageBackend (Milestone 11)."""

import pytest

from app.services.storage.local import LocalStorageBackend


@pytest.mark.unit
def test_sibling_directory_sharing_the_base_name_prefix_is_rejected(tmp_path) -> None:
    """
    A string-prefix check wrongly accepts "<base>_evil" for base "<base>".
    Containment has to be decided on path components, not characters.
    """
    base = tmp_path / "uploads"
    sibling = tmp_path / "uploads_evil"
    sibling.mkdir()
    backend = LocalStorageBackend(base_dir=base)

    with pytest.raises(ValueError):
        backend.save(b"x", "../uploads_evil/stolen.txt")
    assert not (sibling / "stolen.txt").exists()


@pytest.mark.unit
def test_absolute_keys_are_rejected(tmp_path) -> None:
    backend = LocalStorageBackend(base_dir=tmp_path / "uploads")
    with pytest.raises(ValueError):
        backend.save(b"x", "/etc/cron.d/evil")


@pytest.mark.unit
def test_a_key_that_is_the_base_directory_itself_is_rejected(tmp_path) -> None:
    backend = LocalStorageBackend(base_dir=tmp_path / "uploads")
    with pytest.raises(ValueError):
        backend.save(b"x", ".")


@pytest.mark.unit
def test_nested_keys_inside_the_base_still_work(tmp_path) -> None:
    backend = LocalStorageBackend(base_dir=tmp_path / "uploads")
    backend.save(b"ok", "user-1/abc_resume.pdf")
    assert backend.read("user-1/abc_resume.pdf") == b"ok"
