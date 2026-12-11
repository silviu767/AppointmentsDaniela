import pytest
from pathlib import Path
from uuid import uuid4

from backend.models.photos import Photo
from backend.models.reviews import Review

IMG = ("a.jpg", b"fakeimage", "image/jpeg")


# ---------- helpere ----------

def post_review(client, headers, appointment_id, with_photo=False):
    return client.post(
        "/api/reviews",
        data={"appointment_id": appointment_id, "rating": 5, "comment": "ok"},
        files={"photo": IMG} if with_photo else None,
        headers=headers,
    )


def set_status(db_session, review_id, status):
    review = db_session.get(Review, review_id)
    review.status = status
    db_session.commit()


@pytest.fixture()
def review_photo(client, db_session, owner, completed_appointment):
    _, headers = owner
    r = post_review(client, headers, completed_appointment.appointment_id, with_photo=True)
    assert r.status_code == 201, r.text

    review = db_session.query(Review).filter_by(
        appointment_id=completed_appointment.appointment_id).one()
    photo = db_session.query(Photo).filter_by(review_id=review.review_id).one()
    return photo.photo_id, review.review_id


def content_url(photo_id):
    return f"/api/photos/{photo_id}/content"


def test_uploads_returns_404(client):
    uploads_dir = Path("uploads")
    uploads_dir.mkdir(exist_ok=True)
    filename = f"private-test-{uuid4().hex}.jpg"
    file_path = uploads_dir / filename
    file_path.write_bytes(b"test-content")

    try:
        assert client.get("/uploads/orice.jpg").status_code == 404
        assert client.get(f"/uploads/{filename}").status_code == 404
    finally:
        file_path.unlink(missing_ok=True)


def test_old_appointment_photos_endpoint_404(client, completed_appointment):
    r = client.get(f"/api/appointments/{completed_appointment.appointment_id}/photos")
    assert r.status_code == 404



def test_client_cannot_upload_gallery_photo(client, owner):
    _, headers = owner
    r = client.post("/api/admin/photos", files={"file": IMG}, headers=headers) 
    assert r.status_code == 403


def test_admin_uploads_and_deletes_gallery_photo(client, db_session, admin):
    r = client.post("/api/admin/photos", files={"file": IMG}, headers=admin) 
    assert r.status_code == 201, r.text

    photo = (db_session.query(Photo).filter_by(kind="gallery")
             .order_by(Photo.photo_id.desc()).first())

    r = client.delete(f"/api/admin/photos/{photo.photo_id}", headers=admin)
    assert r.status_code == 204


def test_gallery_photo_is_public(client, db_session, admin):
    r = client.post("/api/admin/photos", files={"file": IMG}, headers=admin)
    assert r.status_code == 201, r.text
    assert r.json()["image_url"] == "http://x/y.jpg"

    photo = (db_session.query(Photo).filter_by(kind="gallery")
             .order_by(Photo.photo_id.desc()).first())

    r = client.get(content_url(photo.photo_id), follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"] == "http://x/y.jpg"


def test_media_public_serves_only_public_folder(client):
    assert client.get("/media/public/inexistent.jpg").status_code == 404


# ---------- recenzii ----------

def test_review_without_photo(client, owner, completed_appointment):
    _, headers = owner
    r = post_review(client, headers, completed_appointment.appointment_id)
    assert r.status_code == 201, r.text


def test_review_with_photo(review_photo):
    assert review_photo  

# ---------- acces la poza de recenzie ----------

def test_pending_anonymous_401(client, review_photo):
    photo_id, _ = review_photo
    assert client.get(content_url(photo_id)).status_code == 401


def test_pending_other_user_403(client, review_photo, other):
    photo_id, _ = review_photo
    assert client.get(content_url(photo_id), headers=other).status_code == 403


def test_pending_owner_200(client, review_photo, owner):
    photo_id, _ = review_photo
    assert client.get(content_url(photo_id), headers=owner[1]).status_code == 200


def test_pending_admin_200(client, review_photo, admin):
    photo_id, _ = review_photo
    assert client.get(content_url(photo_id), headers=admin).status_code == 200


def test_approved_becomes_public(client, db_session, review_photo):
    photo_id, review_id = review_photo
    set_status(db_session, review_id, "approved")
    assert client.get(content_url(photo_id)).status_code == 200  


def test_rejected_is_private_again(client, db_session, review_photo, other):
    photo_id, review_id = review_photo

    set_status(db_session, review_id, "approved")
    assert client.get(content_url(photo_id)).status_code == 200

    set_status(db_session, review_id, "rejected")
    assert client.get(content_url(photo_id)).status_code == 401
    assert client.get(content_url(photo_id), headers=other).status_code == 403

def test_unverified_user_cannot_create_review(client, db_session, owner):
    user, headers = owner

    user.email_verified = False
    db_session.commit()

    response = client.post(
        "/api/reviews",
        headers = headers,
        data = {"appointment_id": 1,
                "rating": 5,},
    )

    assert response.status_code == 403