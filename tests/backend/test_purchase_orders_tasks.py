"""
Tests for purchase order and task API endpoints.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def reset_in_memory_state():
    """Purchase orders and tasks live in module-level lists, so clear them around each test."""
    main.purchase_orders.clear()
    main.tasks.clear()
    yield
    main.purchase_orders.clear()
    main.tasks.clear()


def po_payload(backlog_item_id="1", **overrides):
    payload = {
        "backlog_item_id": backlog_item_id,
        "supplier_name": "FilterMax Inc",
        "quantity": 350,
        "unit_cost": 58.0,
        "expected_delivery_date": "2026-12-31",
        "notes": "Rush",
    }
    payload.update(overrides)
    return payload


class TestPurchaseOrderEndpoints:
    """Test suite for purchase order endpoints."""

    def test_create_purchase_order(self, client):
        """Test creating a purchase order returns the full PurchaseOrder."""
        response = client.post("/api/purchase-orders", json=po_payload())
        assert response.status_code == 201

        po = response.json()
        for field in ["id", "backlog_item_id", "supplier_name", "quantity", "unit_cost",
                      "expected_delivery_date", "status", "created_date", "notes"]:
            assert field in po
        assert po["backlog_item_id"] == "1"
        assert po["quantity"] == 350
        assert po["status"] == "Pending"

    def test_get_purchase_order_by_backlog_item(self, client):
        """Test fetching a purchase order after creating it."""
        created = client.post("/api/purchase-orders", json=po_payload()).json()

        response = client.get("/api/purchase-orders/1")
        assert response.status_code == 200
        assert response.json()["id"] == created["id"]

    def test_get_nonexistent_purchase_order(self, client):
        """Test getting a purchase order for a backlog item without one."""
        response = client.get("/api/purchase-orders/1")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_create_purchase_order_unknown_backlog_item(self, client):
        """Test creating a purchase order for a backlog item that does not exist."""
        response = client.post("/api/purchase-orders", json=po_payload("does-not-exist"))
        assert response.status_code == 404

    def test_create_duplicate_purchase_order(self, client):
        """Test that a backlog item cannot get a second purchase order."""
        assert client.post("/api/purchase-orders", json=po_payload()).status_code == 201
        response = client.post("/api/purchase-orders", json=po_payload())
        assert response.status_code == 409

    @pytest.mark.parametrize("override", [
        {"supplier_name": "   "},
        {"quantity": 0},
        {"unit_cost": -1},
    ])
    def test_create_purchase_order_invalid_input(self, client, override):
        """Test that blank supplier, non-positive quantity and negative cost are rejected."""
        response = client.post("/api/purchase-orders", json=po_payload(**override))
        assert response.status_code == 400

    def test_create_purchase_order_missing_fields(self, client):
        """Test that missing required fields fail Pydantic validation."""
        response = client.post("/api/purchase-orders", json={"backlog_item_id": "1"})
        assert response.status_code == 422

    def test_backlog_reflects_purchase_order(self, client):
        """Test that /api/backlog flags items that now have a purchase order."""
        client.post("/api/purchase-orders", json=po_payload("1"))

        items = {item["id"]: item for item in client.get("/api/backlog").json()}
        assert items["1"]["has_purchase_order"] is True
        assert items["2"]["has_purchase_order"] is False


class TestTaskEndpoints:
    """Test suite for task endpoints."""

    def create_task(self, client, **overrides):
        payload = {"title": "Call supplier", "priority": "high", "dueDate": "2026-12-10"}
        payload.update(overrides)
        return client.post("/api/tasks", json=payload)

    def test_get_tasks_empty(self, client):
        """Test that tasks start empty."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client):
        """Test creating a task returns the shape the client renders."""
        response = self.create_task(client)
        assert response.status_code == 201

        task = response.json()
        assert task["title"] == "Call supplier"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2026-12-10"
        assert task["status"] == "pending"
        assert isinstance(task["id"], str)

    def test_create_task_blank_title(self, client):
        """Test that a blank title is rejected."""
        assert self.create_task(client, title="  ").status_code == 400

    def test_get_tasks_newest_first(self, client):
        """Test that tasks are returned newest first."""
        self.create_task(client, title="first")
        self.create_task(client, title="second")

        titles = [t["title"] for t in client.get("/api/tasks").json()]
        assert titles == ["second", "first"]

    def test_toggle_task(self, client):
        """Test toggling a task between pending and completed."""
        task_id = self.create_task(client).json()["id"]

        assert client.patch(f"/api/tasks/{task_id}").json()["status"] == "completed"
        assert client.patch(f"/api/tasks/{task_id}").json()["status"] == "pending"

    def test_delete_task(self, client):
        """Test deleting a task removes it."""
        task_id = self.create_task(client).json()["id"]

        assert client.delete(f"/api/tasks/{task_id}").status_code == 200
        assert client.get("/api/tasks").json() == []

    def test_toggle_and_delete_nonexistent_task(self, client):
        """Test 404 handling for unknown task ids."""
        assert client.patch("/api/tasks/nope").status_code == 404
        assert client.delete("/api/tasks/nope").status_code == 404
