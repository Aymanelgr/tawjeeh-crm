from types import SimpleNamespace

from app.api.routers import media
from app.core.security import CurrentUser, get_current_user
from app.main import app


def test_manager_can_upload_and_read_image(client, tmp_path, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        username="manager",
        subject="manager-id",
        email="manager@example.com",
        roles={"manager"},
    )
    monkeypatch.setattr(
        media,
        "get_settings",
        lambda: SimpleNamespace(
            allowed_image_type_set={"image/png"},
            max_upload_mb=1,
            upload_dir=tmp_path,
        ),
    )

    response = client.post(
        "/api/v1/media/upload",
        files={"file": ("campaign.png", b"\x89PNG\r\n\x1a\nmock", "image/png")},
    )
    assert response.status_code == 201, response.text
    url = response.json()["url"]
    download = client.get(url)
    assert download.status_code == 200
    assert download.content.startswith(b"\x89PNG")

    invalid = client.post(
        "/api/v1/media/upload",
        files={"file": ("fake.png", b"not-a-real-image", "image/png")},
    )
    assert invalid.status_code == 415


def test_upload_rejections_and_missing_media(client, tmp_path, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        username="admin", subject="admin-id", email=None, roles={"admin"}
    )
    monkeypatch.setattr(
        media,
        "get_settings",
        lambda: SimpleNamespace(
            allowed_image_type_set={"image/png"},
            max_upload_mb=0,
            upload_dir=tmp_path,
        ),
    )
    unsupported = client.post(
        "/api/v1/media/upload", files={"file": ("x.txt", b"hello", "text/plain")}
    )
    assert unsupported.status_code == 415
    too_large = client.post(
        "/api/v1/media/upload", files={"file": ("x.png", b"x", "image/png")}
    )
    assert too_large.status_code == 413

    monkeypatch.setattr(
        media,
        "get_settings",
        lambda: SimpleNamespace(
            allowed_image_type_set={"image/png"},
            max_upload_mb=1,
            upload_dir=tmp_path,
        ),
    )
    empty = client.post(
        "/api/v1/media/upload", files={"file": ("empty.png", b"", "image/png")}
    )
    assert empty.status_code == 400
    assert client.get("/media/does-not-exist.png").status_code == 404
    assert client.get("/media/../secret.txt").status_code in {404, 422}
