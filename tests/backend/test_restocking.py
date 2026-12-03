"""
Tests for restocking order API endpoints and the restocking fields on demand forecasts.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def clear_restocking_orders():
    """Restocking orders are stored in memory, so reset them to keep tests independent."""
    main.restocking_orders.clear()
    yield
    main.restocking_orders.clear()


def _forecasts(client):
    return {f["item_sku"]: f for f in client.get("/api/demand").json()}


class TestDemandRestockingFields:
    """Test suite for the restocking fields added to demand forecasts."""

    def test_demand_forecast_restocking_fields(self, client):
        """Test that every forecast carries cost, stock and lead time."""
        data = client.get("/api/demand").json()
        assert len(data) > 0

        for forecast in data:
            assert isinstance(forecast["unit_cost"], (int, float))
            assert isinstance(forecast["quantity_on_hand"], int)
            assert isinstance(forecast["lead_time_days"], int)
            assert forecast["unit_cost"] > 0
            assert forecast["quantity_on_hand"] >= 0
            assert forecast["lead_time_days"] > 0


class TestRestockingOrderEndpoints:
    """Test suite for restocking order endpoints."""

    def test_get_restocking_orders_empty(self, client):
        """Test that no orders are returned before any are submitted."""
        response = client.get("/api/restocking-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restocking_order(self, client):
        """Test submitting a valid restocking order."""
        forecasts = _forecasts(client)
        response = client.post(
            "/api/restocking-orders",
            json={"budget": 50000, "items": [{"item_sku": "WDG-001", "quantity": 100}]},
        )
        assert response.status_code == 201

        order = response.json()
        assert order["order_number"].startswith("RST-")
        assert order["status"] == "Submitted"
        assert order["budget"] == 50000
        assert len(order["items"]) == 1
        assert order["items"][0]["sku"] == "WDG-001"
        assert order["items"][0]["quantity"] == 100
        assert abs(order["total_cost"] - 100 * forecasts["WDG-001"]["unit_cost"]) < 0.01

    def test_restocking_order_lead_time_is_slowest_item(self, client):
        """Test that order lead time equals the longest item lead time."""
        forecasts = _forecasts(client)
        skus = ["FLT-405", "CTL-330"]
        response = client.post(
            "/api/restocking-orders",
            json={"budget": 100000, "items": [{"item_sku": s, "quantity": 10} for s in skus]},
        )
        assert response.status_code == 201

        order = response.json()
        expected = max(forecasts[s]["lead_time_days"] for s in skus)
        assert order["lead_time_days"] == expected
        assert order["expected_delivery"] > order["submitted_date"]

    def test_restocking_order_total_uses_server_costs(self, client):
        """Test that the total is computed from server data and equals the sum of lines."""
        response = client.post(
            "/api/restocking-orders",
            json={
                "budget": 100000,
                "items": [
                    {"item_sku": "GSK-203", "quantity": 50},
                    {"item_sku": "SNR-420", "quantity": 20},
                ],
            },
        )
        order = response.json()
        assert abs(order["total_cost"] - sum(i["line_total"] for i in order["items"])) < 0.01

    def test_created_order_appears_in_list(self, client):
        """Test that a submitted order is returned by the list endpoint."""
        created = client.post(
            "/api/restocking-orders",
            json={"budget": 50000, "items": [{"item_sku": "BRG-102", "quantity": 5}]},
        ).json()

        orders = client.get("/api/restocking-orders").json()
        assert len(orders) == 1
        assert orders[0]["id"] == created["id"]

    def test_restocking_orders_newest_first(self, client):
        """Test that the list is ordered newest first."""
        for qty in (1, 2):
            client.post(
                "/api/restocking-orders",
                json={"budget": 50000, "items": [{"item_sku": "BRG-102", "quantity": qty}]},
            )

        orders = client.get("/api/restocking-orders").json()
        assert [o["items"][0]["quantity"] for o in orders] == [2, 1]

    def test_create_order_exceeding_budget(self, client):
        """Test that an order costing more than the budget is rejected."""
        response = client.post(
            "/api/restocking-orders",
            json={"budget": 100, "items": [{"item_sku": "WDG-001", "quantity": 100}]},
        )
        assert response.status_code == 400
        assert "budget" in response.json()["detail"].lower()
        assert client.get("/api/restocking-orders").json() == []

    def test_create_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected."""
        response = client.post(
            "/api/restocking-orders",
            json={"budget": 50000, "items": [{"item_sku": "NOPE-999", "quantity": 1}]},
        )
        assert response.status_code == 400
        assert "unknown sku" in response.json()["detail"].lower()

    def test_create_order_duplicate_sku(self, client):
        """Test that the same SKU cannot appear twice in one order."""
        response = client.post(
            "/api/restocking-orders",
            json={
                "budget": 50000,
                "items": [
                    {"item_sku": "WDG-001", "quantity": 1},
                    {"item_sku": "WDG-001", "quantity": 2},
                ],
            },
        )
        assert response.status_code == 400
        assert "duplicate" in response.json()["detail"].lower()

    def test_create_order_empty_items(self, client):
        """Test that an order with no items fails validation."""
        response = client.post("/api/restocking-orders", json={"budget": 1000, "items": []})
        assert response.status_code == 422

    def test_create_order_invalid_quantity(self, client):
        """Test that zero or negative quantities fail validation."""
        for qty in (0, -5):
            response = client.post(
                "/api/restocking-orders",
                json={"budget": 50000, "items": [{"item_sku": "WDG-001", "quantity": qty}]},
            )
            assert response.status_code == 422

    def test_create_order_negative_budget(self, client):
        """Test that a negative budget fails validation."""
        response = client.post(
            "/api/restocking-orders",
            json={"budget": -1, "items": [{"item_sku": "WDG-001", "quantity": 1}]},
        )
        assert response.status_code == 422
