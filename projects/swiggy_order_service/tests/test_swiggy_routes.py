from fastapi.testclient import TestClient
from swiggy_order_service.app import app

client = TestClient(app)


class TestRootEndpoints:
    """Test cases for root and about endpoints"""

    def test_read_root(self):
        """Test GET / returns welcome message"""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Welcome to Swiggy order service"
        assert data["status"] == "healthy!!"

    def test_about(self):
        """Test GET /about returns API metadata"""
        response = client.get("/about")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "order service"
        assert data["team"] == "backend platform"
        assert data["region"] == "AP South 1"
        assert data["version"] == "1.0.0"


class TestOrderEndpoints:
    """Test cases for order-related endpoints"""

    def test_list_orders(self):
        """Test GET /orders returns list of orders"""
        response = client.get("/orders")
        assert response.status_code == 200
        data = response.json()
        assert "orders" in data
        assert isinstance(data["orders"], list)
        assert len(data["orders"]) == 3

    def test_list_orders_structure(self):
        """Test that orders have correct structure"""
        response = client.get("/orders")
        assert response.status_code == 200
        data = response.json()
        orders = data["orders"]
        for order in orders:
            assert "id" in order
            assert "item" in order
            assert "status" in order
            assert isinstance(order["id"], int)
            assert isinstance(order["item"], str)
            assert isinstance(order["status"], str)

    def test_list_orders_content(self):
        """Test specific order content"""
        response = client.get("/orders")
        assert response.status_code == 200
        data = response.json()
        orders = data["orders"]
        assert orders[0]["id"] == 1
        assert orders[0]["item"] == "Butter Chicken"
        assert orders[0]["status"] == "delivered"
        assert orders[1]["id"] == 2
        assert orders[1]["item"] == "Masala Dosa"
        assert orders[1]["status"] == "preparing"

    def test_get_active_orders(self):
        """Test GET /orders/active returns active orders"""
        response = client.get("/orders/active")
        assert response.status_code == 200
        data = response.json()
        assert "active_orders" in data
        assert isinstance(data["active_orders"], list)

    def test_get_active_orders_content(self):
        """Test active orders content"""
        response = client.get("/orders/active")
        assert response.status_code == 200
        data = response.json()
        active_orders = data["active_orders"]
        assert len(active_orders) == 1
        assert active_orders[0]["id"] == 1
        assert active_orders[0]["item"] == "Masala Dosa"
        assert active_orders[0]["status"] == "out for delivery"

    def test_get_order_status(self):
        """Test GET /order/status returns admin stats"""
        response = client.get("/order/status")
        assert response.status_code == 200
        data = response.json()
        assert "total_today" in data
        assert "top_city" in data
        assert data["total_today"] == 340_233
        assert data["top_city"] == "Bengaluru"


class TestDebugEndpoints:
    """Test cases for debug endpoints"""

    def test_request_info(self):
        """Test GET /debug/request_info returns request details"""
        response = client.get("/debug/request_info")
        assert response.status_code == 200
        data = response.json()
        assert "method" in data
        assert "url" in data
        assert "headers" in data
        assert "path_params" in data
        assert "query_params" in data

    def test_request_info_method(self):
        """Test request info method is GET"""
        response = client.get("/debug/request_info")
        assert response.status_code == 200
        data = response.json()
        assert data["method"] == "GET"

    def test_request_info_url(self):
        """Test request info contains correct URL"""
        response = client.get("/debug/request_info")
        assert response.status_code == 200
        data = response.json()
        assert "debug/request_info" in data["url"]

    def test_request_info_headers_structure(self):
        """Test request info headers is a dict"""
        response = client.get("/debug/request_info")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data["headers"], dict)

    def test_request_info_with_query_params(self):
        """Test request info with query parameters"""
        response = client.get("/debug/request_info?test=123")
        assert response.status_code == 200
        data = response.json()
        assert data["query_params"]["test"] == "123"


class TestResponseCodes:
    """Test cases for HTTP response codes"""

    def test_root_returns_200(self):
        """Test root endpoint returns 200"""
        response = client.get("/")
        assert response.status_code == 200

    def test_about_returns_200(self):
        """Test about endpoint returns 200"""
        response = client.get("/about")
        assert response.status_code == 200

    def test_orders_returns_200(self):
        """Test orders endpoint returns 200"""
        response = client.get("/orders")
        assert response.status_code == 200

    def test_active_orders_returns_200(self):
        """Test active orders endpoint returns 200"""
        response = client.get("/orders/active")
        assert response.status_code == 200

    def test_order_status_returns_200(self):
        """Test order status endpoint returns 200"""
        response = client.get("/order/status")
        assert response.status_code == 200

    def test_request_info_returns_200(self):
        """Test request info endpoint returns 200"""
        response = client.get("/debug/request_info")
        assert response.status_code == 200


class TestInvalidEndpoints:
    """Test cases for invalid endpoints"""

    def test_invalid_endpoint_returns_404(self):
        """Test invalid endpoint returns 404"""
        response = client.get("/invalid")
        assert response.status_code == 404
