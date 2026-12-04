from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.auth import create_token, current_user, verify_password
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
           l.offer_mode, l.title, l.description, l.capacity,
           l.capacity - l.allocated_count AS available_count,
           l.price_cents, l.starts_at, l.ends_at, l.created_at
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
) -> list[dict]:
    sql = LISTING_VIEW
    params: tuple = ()
    if category is not None:
        sql += " WHERE l.category = %s"
        params = (category,)
    sql += " ORDER BY l.created_at DESC, l.id DESC LIMIT 100"
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


@app.get("/listings/{listing_id}")
def get_listing(listing_id: int) -> dict:
    with connect() as conn:
        listing = conn.execute(LISTING_VIEW + " WHERE l.id = %s", (listing_id,)).fetchone()
    if listing is None:
        raise not_found("Listing")
    return listing


@app.post("/listings", status_code=status.HTTP_201_CREATED)
def create_listing(body: ListingCreate, user: dict = Depends(current_user)) -> dict:
    with connect() as conn:
        created = conn.execute(
            """
            INSERT INTO listings
                (owner_id, category, offer_mode, title, description, capacity,
                 price_cents, starts_at, ends_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                user["id"], body.category, body.offer_mode, body.title,
                body.description, body.capacity, body.price_cents,
                body.starts_at, body.ends_at,
            ),
        ).fetchone()
        return conn.execute(LISTING_VIEW + " WHERE l.id = %s", (created["id"],)).fetchone()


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
            SELECT id, listing_id, reservation_id, kind, message, created_at
            FROM notifications WHERE user_id = %s
            ORDER BY created_at DESC, id DESC LIMIT 100
            """,
            (user["id"],),
        ).fetchall()
