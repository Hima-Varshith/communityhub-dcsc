"""Controlled local API workload. Run against demo-only data."""

import os
import random
import uuid

from locust import HttpUser, between, task


class ListingReadUser(HttpUser):
    wait_time = between(0.2, 0.6)

    def on_start(self):
        rows = self.client.get("/listings", name="GET /listings").json()
        self.ids = [row["id"] for row in rows]

    @task(2)
    def browse(self):
        self.client.get("/listings", name="GET /listings")

    @task(1)
    def detail(self):
        if self.ids:
            self.client.get(f"/listings/{random.choice(self.ids)}", name="GET /listings/:id")


class CommunityUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        password = os.environ["DEMO_PASSWORD"]
        self.alex = self.client.post(
            "/auth/login", json={"email": "alex@example.test", "password": password},
            name="POST /auth/login",
        ).json()["access_token"]
        self.sam = self.client.post(
            "/auth/login", json={"email": "sam@example.test", "password": password},
            name="POST /auth/login",
        ).json()["access_token"]

    @task(5)
    def browse(self):
        self.client.get("/listings", name="GET /listings")

    @task(3)
    def detail(self):
        with self.client.get("/listings", name="GET /listings", catch_response=True) as response:
            if response.status_code != 200:
                response.failure("Could not load listings")
                return
            rows = response.json()
            if not rows:
                response.failure("No listings available")
                return
        self.client.get(f"/listings/{random.choice(rows)['id']}", name="GET /listings/:id")

    @task(1)
    def reservation_cycle(self):
        title = f"Load test {uuid.uuid4().hex[:12]}"
        with self.client.post(
            "/listings", name="POST /listings", catch_response=True,
            headers={"Authorization": f"Bearer {self.alex}"},
            json={"category": "ITEM", "offer_mode": "DONATE", "title": title,
                  "description": "Temporary load test item", "capacity": 1},
        ) as created:
            if created.status_code != 201:
                created.failure("Could not create listing")
                return
            listing_id = created.json()["id"]
        with self.client.post(
            f"/listings/{listing_id}/reservations", name="POST /listings/:id/reservations",
            catch_response=True, headers={"Authorization": f"Bearer {self.sam}"},
        ) as held:
            if held.status_code != 201:
                held.failure("Could not reserve new listing")
                return
            reservation_id = held.json()["id"]
        self.client.post(
            f"/reservations/{reservation_id}/cancel", name="POST /reservations/:id/cancel",
            headers={"Authorization": f"Bearer {self.sam}"},
        )
