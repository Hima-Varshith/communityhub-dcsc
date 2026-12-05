import logging
import uuid
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, UploadFile, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from google.api_core.exceptions import GoogleAPICallError
from google.auth.exceptions import GoogleAuthError

from app.auth import create_token, current_user, verify_password
from app import cache, images
from app.db import connect
from app.reservations import (
    join_waitlist,
    my_reservations,
    my_waitlist,
    reservation_action,
    reserve,
)
from app.schemas import ListingCreate, LoginRequest

app = FastAPI(title="CommunityHub API")
logger = logging.getLogger(__name__)


@app.exception_handler(RequestValidationError)
async def invalid_request(_, error: RequestValidationError) -> JSONResponse:
    first_issue = error.errors()[0]
    return JSONResponse(
        status_code=422,
        content={
            "detail": {
                "code": "INVALID_INPUT",
                "message": first_issue["msg"],
                "field": ".".join(str(part) for part in first_issue["loc"]),
            }
        },
    )

LISTING_VIEW = """
    SELECT l.id, l.owner_id, u.display_name AS owner_name, l.category,
           l.offer_mode, l.title, l.description, l.location, l.capacity,
           l.capacity - l.allocated_count AS available_count,
           (SELECT count(*) FROM reservations r WHERE r.listing_id = l.id AND r.status = 'CONFIRMED') AS confirmed_count,
           l.price_cents, l.starts_at, l.ends_at, l.created_at,
           CASE WHEN l.image_object_name IS NOT NULL THEN '/listings/' || l.id || '/image'
                WHEN l.seed_key IN ('lamp', 'books', 'chair', 'tutoring', 'moving', 'badminton')
                THEN '/demo-images/' || l.seed_key
                ELSE NULL END AS image_path
    FROM listings l JOIN users u ON u.id = l.owner_id
"""


def not_found(resource: str) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={"code": "NOT_FOUND", "message": f"{resource} not found."},
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/auth/login", response_model=None)
def login(body: LoginRequest) -> dict | JSONResponse:
    with connect() as conn:
        user = conn.execute(
            "SELECT id, email, display_name, password_hash FROM users WHERE email = %s",
            (body.email.lower().strip(),),
        ).fetchone()
    if user is None or not verify_password(body.password, user["password_hash"]):
        return JSONResponse(
            status_code=401,
            content={"detail": {"code": "INVALID_CREDENTIALS", "message": "Invalid email or password."}},
        )
    token, expires_at = create_token(user["id"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires_at,
        "user": {"id": user["id"], "email": user["email"], "display_name": user["display_name"]},
    }


@app.get("/listings")
def list_listings(
    category: Literal["ITEM", "SERVICE", "ACTIVITY"] | None = None,
    q: str = Query(default="", max_length=100),
    sort: Literal["newest", "oldest", "title"] = "newest",
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    q = q.strip()
    use_cache = not q and sort == "newest" and limit == 100 and offset == 0
    key = category or "all"
    cached = cache.get(key) if use_cache else None
    if cached is not None:
        if not cached:
            return cached
        with connect() as conn:
            available = conn.execute(
                """SELECT l.id, l.capacity - l.allocated_count AS available_count,
                          (SELECT count(*) FROM reservations r WHERE r.listing_id = l.id AND r.status = 'CONFIRMED') AS confirmed_count
                   FROM listings l WHERE l.id = ANY(%s)""",
                ([listing["id"] for listing in cached],),
            ).fetchall()
        counts = {row["id"]: {"available_count": row["available_count"], "confirmed_count": row["confirmed_count"]} for row in available}
        return [{**listing, **counts[listing["id"]]} for listing in cached if listing["id"] in counts]
    sql = LISTING_VIEW
    conditions = []
    params = []
    if category is not None:
        conditions.append("l.category = %s")
        params.append(category)
    if q:
        conditions.append("(l.title ILIKE %s OR l.description ILIKE %s)")
        params.extend([f"%{q}%", f"%{q}%"])
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    order = {
        "newest": "l.created_at DESC, l.id DESC",
        "oldest": "l.created_at ASC, l.id ASC",
        "title": "lower(l.title) ASC, l.id DESC",
    }[sort]
    sql += f" ORDER BY {order} LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    with connect() as conn:
        listings = conn.execute(sql, params).fetchall()
    if use_cache:
        cache.put(key, listings)
    return listings


@app.get("/listings/{listing_id}")
def get_listing(listing_id: int) -> dict:
    cached = cache.get(str(listing_id))
    if cached is not None:
        with connect() as conn:
            count = conn.execute(
                """SELECT l.capacity - l.allocated_count AS available_count,
                          (SELECT count(*) FROM reservations r WHERE r.listing_id = l.id AND r.status = 'CONFIRMED') AS confirmed_count
                   FROM listings l WHERE l.id = %s""",
                (listing_id,),
            ).fetchone()
        if count is None:
            raise not_found("Listing")
        return {**cached, "available_count": count["available_count"], "confirmed_count": count["confirmed_count"]}
    with connect() as conn:
        listing = conn.execute(LISTING_VIEW + " WHERE l.id = %s", (listing_id,)).fetchone()
    if listing is None:
        raise not_found("Listing")
    cache.put(str(listing_id), listing)
    return listing


@app.post("/listings", status_code=status.HTTP_201_CREATED)
def create_listing(body: ListingCreate, user: dict = Depends(current_user)) -> dict:
    with connect() as conn:
        created = conn.execute(
            """
            INSERT INTO listings
                (owner_id, category, offer_mode, title, description, location, capacity,
                 price_cents, starts_at, ends_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                user["id"], body.category, body.offer_mode, body.title,
                body.description, body.location, body.capacity, body.price_cents,
                body.starts_at, body.ends_at,
            ),
        ).fetchone()
        listing = conn.execute(LISTING_VIEW + " WHERE l.id = %s", (created["id"],)).fetchone()
    cache.invalidate_collections()
    return listing


@app.post("/listings/{listing_id}/image", status_code=status.HTTP_201_CREATED)
def add_listing_image(listing_id: int, file: UploadFile, user: dict = Depends(current_user)) -> dict:
    with connect() as conn:
        listing = conn.execute(
            "SELECT owner_id, image_object_name FROM listings WHERE id = %s", (listing_id,)
        ).fetchone()
    if listing is None:
        raise not_found("Listing")
    if listing["owner_id"] != user["id"]:
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "Only the owner can add an image."})
    if listing["image_object_name"] is not None:
        raise HTTPException(409, detail={"code": "IMAGE_EXISTS", "message": "This listing already has an image."})
    if not images.enabled():
        raise HTTPException(503, detail={"code": "IMAGES_DISABLED", "message": "Image upload is not configured."})
    content_type = file.content_type or ""
    image_type = images.IMAGE_TYPES.get(content_type)
    data = file.file.read(images.MAX_IMAGE_BYTES + 1)
    if image_type is None or not data or len(data) > images.MAX_IMAGE_BYTES or not image_type[1](data):
        raise HTTPException(422, detail={"code": "INVALID_IMAGE", "message": "Use a JPEG, PNG, or WebP image up to 5 MB."})
    object_name = f"listings/{listing_id}/{uuid.uuid4().hex}.{image_type[0]}"
    try:
        images.upload(object_name, data, content_type)
    except (GoogleAPICallError, GoogleAuthError, OSError):
        logger.exception("Listing image upload failed for listing %s", listing_id)
        raise HTTPException(502, detail={"code": "IMAGE_STORAGE_ERROR", "message": "Image storage is unavailable."})
    try:
        with connect() as conn:
            changed = conn.execute(
                """UPDATE listings SET image_object_name = %s, image_content_type = %s
                   WHERE id = %s AND owner_id = %s AND image_object_name IS NULL RETURNING id""",
                (object_name, content_type, listing_id, user["id"]),
            ).fetchone()
    except Exception:
        try:
            images.delete(object_name)
        except Exception:
            logger.exception("Could not remove orphan image %s", object_name)
        raise
    if changed is None:
        try:
            images.delete(object_name)
        except Exception:
            logger.exception("Could not remove duplicate image %s", object_name)
        raise HTTPException(409, detail={"code": "IMAGE_EXISTS", "message": "This listing already has an image."})
    cache.invalidate_listing(listing_id)
    cache.invalidate_collections()
    return get_listing(listing_id)


@app.get("/listings/{listing_id}/image")
def get_listing_image(listing_id: int) -> Response:
    with connect() as conn:
        listing = conn.execute(
            "SELECT image_object_name, image_content_type FROM listings WHERE id = %s", (listing_id,)
        ).fetchone()
    if listing is None or listing["image_object_name"] is None:
        raise not_found("Image")
    if not images.enabled():
        raise HTTPException(503, detail={"code": "IMAGES_DISABLED", "message": "Image storage is not configured."})
    try:
        data = images.download(listing["image_object_name"])
    except (GoogleAPICallError, GoogleAuthError, OSError):
        logger.exception("Listing image read failed for listing %s", listing_id)
        raise HTTPException(502, detail={"code": "IMAGE_STORAGE_ERROR", "message": "Image storage is unavailable."})
    return Response(content=data, media_type=listing["image_content_type"], headers={"Cache-Control": "private, max-age=60"})


@app.get("/demo-images/{name}")
def get_demo_image(name: str) -> FileResponse:
    if name not in {"lamp", "books", "chair", "tutoring", "moving", "badminton"}:
        raise not_found("Image")
    return FileResponse(
        Path(__file__).parent / "demo_images" / f"{name}.jpg",
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.post("/listings/{listing_id}/reservations", status_code=status.HTTP_201_CREATED, response_model=None)
def create_reservation(listing_id: int, user: dict = Depends(current_user)) -> dict | JSONResponse:
    return reserve(listing_id, user["id"])


@app.post("/reservations/{reservation_id}/confirm", response_model=None)
def confirm_reservation(reservation_id: int, user: dict = Depends(current_user)) -> dict | JSONResponse:
    return reservation_action(reservation_id, user["id"], "confirm")


@app.post("/reservations/{reservation_id}/cancel", response_model=None)
def cancel_reservation(reservation_id: int, user: dict = Depends(current_user)) -> dict | JSONResponse:
    return reservation_action(reservation_id, user["id"], "cancel")


@app.post("/listings/{listing_id}/waitlist", status_code=status.HTTP_201_CREATED, response_model=None)
def create_waitlist_entry(listing_id: int, user: dict = Depends(current_user)) -> dict | JSONResponse:
    return join_waitlist(listing_id, user["id"])


@app.get("/me/reservations")
def get_my_reservations(user: dict = Depends(current_user)) -> list[dict]:
    return my_reservations(user["id"])


@app.get("/me/waitlist")
def get_my_waitlist(user: dict = Depends(current_user)) -> list[dict]:
    return my_waitlist(user["id"])


@app.get("/me/notifications")
def get_my_notifications(user: dict = Depends(current_user)) -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """
            SELECT n.id, n.listing_id, l.title AS listing_title, n.reservation_id,
                   n.kind, n.message, n.created_at,
                   r.status AS reservation_status, r.expires_at AS reservation_expires_at
            FROM notifications n JOIN listings l ON l.id = n.listing_id
            LEFT JOIN reservations r ON r.id = n.reservation_id
            WHERE n.user_id = %s
            ORDER BY n.created_at DESC, n.id DESC LIMIT 100
            """,
            (user["id"],),
        ).fetchall()
