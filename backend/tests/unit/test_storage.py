import io
import uuid

import pytest

from app.core.errors import BadRequest, NotFound
from app.modules.documents import storage


def test_safe_file_name_strips_paths_and_specials():
    assert storage.safe_file_name("../../etc/passwd") == "passwd"
    assert storage.safe_file_name("mon CV (final).pdf") == "mon_CV_final_.pdf"
    assert storage.safe_file_name("") == "document"


def test_path_traversal_blocked():
    with pytest.raises(NotFound):
        storage.path_for("../../outside.txt")


@pytest.mark.parametrize("name", ["virus.exe", "script.sh", "noext"])
def test_forbidden_extensions(name):
    with pytest.raises(BadRequest):
        storage.check_extension(name)


def test_save_rejects_empty_and_writes_content():
    key = storage.build_key(uuid.uuid4(), uuid.uuid4(), "cv.pdf")
    with pytest.raises(BadRequest):
        storage.save(key, io.BytesIO(b""))
    assert not storage.path_for(key).exists()
    assert storage.save(key, io.BytesIO(b"hello")) == 5
    assert storage.path_for(key).read_bytes() == b"hello"
    storage.delete(key)
