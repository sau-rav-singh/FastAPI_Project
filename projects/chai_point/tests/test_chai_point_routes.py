from chai_point.app import app
from fastapi.testclient import TestClient

client = TestClient(app)


class TestMenuEndpoints:
    """Test cases for menu endpoints"""

    def test_get_full_menu(self):
        """Test GET /menu returns entire menu"""
        response = client.get("/menu")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["count"] == 33
        assert isinstance(data["items"], list)
        assert len(data["items"]) == 33

    def test_get_menu_by_category(self):
        """Test GET /menu?category=chai returns chai category"""
        response = client.get("/menu?category=chai")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["count"] == 7
        assert isinstance(data["items"], list)
        assert len(data["items"]) == 7
        assert data["items"][0]["id"] == 1
        assert data["items"][0]["name"] == "Adrak Chai"

    def test_get_menu_by_category_is_case_insensitive(self):
        response = client.get("/menu?category=CHAI")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 7
        assert [item["id"] for item in data["items"]] == list(range(1, 8))

    def test_get_menu_invalid_category(self):
        """Test GET /menu?category=invalid returns 404"""
        response = client.get("/menu?category=invalid_category")
        assert response.status_code == 404

    def test_get_menu_by_category_filter_coffee(self):
        """Test GET /menu?category=filter_coffee returns filter_coffee category"""
        response = client.get("/menu?category=filter_coffee")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["count"] == 3
        assert isinstance(data["items"], list)
        assert len(data["items"]) == 3
        assert data["items"][0]["id"] == 8

    def test_get_menu_by_category_black_chai(self):
        """Test GET /menu?category=black_chai returns black_chai category"""
        response = client.get("/menu?category=black_chai")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["count"] == 6
        assert isinstance(data["items"], list)
        assert len(data["items"]) == 6
        assert data["items"][0]["id"] == 11

    def test_get_menu_by_category_green_tea_herbal(self):
        """Test GET /menu?category=green_tea_herbal returns green_tea_herbal category"""
        response = client.get("/menu?category=green_tea_herbal")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["count"] == 4
        assert isinstance(data["items"], list)
        assert len(data["items"]) == 4
        assert data["items"][0]["id"] == 17

    def test_get_menu_by_category_shakes_coolers(self):
        """Test GET /menu?category=shakes_coolers returns shakes_coolers category"""
        response = client.get("/menu?category=shakes_coolers")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["count"] == 10
        assert isinstance(data["items"], list)
        assert len(data["items"]) == 10
        assert data["items"][0]["id"] == 21

    def test_get_menu_by_category_combos(self):
        """Test GET /menu?category=combos returns combos category"""
        response = client.get("/menu?category=combos")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["count"] == 3
        assert isinstance(data["items"], list)
        assert len(data["items"]) == 3
        assert data["items"][0]["id"] == 31

    def test_get_item_by_id_valid(self):
        """Test GET /menu/{item_id} with valid ID"""
        response = client.get("/menu/1")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == 1
        assert data["name"] == "Adrak Chai"
        assert data["price"] == 89
        assert "description" in data

    def test_get_item_by_id_valid_multiple(self):
        """Test GET /menu/{item_id} with multiple valid IDs"""
        test_ids = [1, 7, 8, 10, 11, 16, 17, 20, 21, 30, 31, 33]
        for item_id in test_ids:
            response = client.get(f"/menu/{item_id}")
            assert response.status_code == 200
            data = response.json()
            assert data["id"] == item_id
            assert "name" in data
            assert "price" in data
            assert "description" in data

    def test_get_item_by_id_invalid(self):
        """Test GET /menu/{item_id} with invalid ID"""
        response = client.get("/menu/999")
        assert response.status_code == 404

    def test_get_item_by_id_zero(self):
        """Test GET /menu/{item_id} with ID 0"""
        response = client.get("/menu/0")
        assert response.status_code == 404

    def test_get_item_by_id_negative(self):
        """Test GET /menu/{item_id} with negative ID"""
        response = client.get("/menu/-1")
        assert response.status_code == 404

    def test_get_item_structure(self):
        """Test that item has correct structure"""
        response = client.get("/menu/1")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)
        assert set(data.keys()) == {"id", "name", "category", "price", "description", "available"}
        assert isinstance(data["id"], int)
        assert isinstance(data["name"], str)
        assert isinstance(data["category"], str)
        assert isinstance(data["price"], float)
        assert isinstance(data["description"], str)
        assert isinstance(data["available"], bool)

    def test_menu_categories_are_lists(self):
        """Test that menu items is a list"""
        response = client.get("/menu")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data["items"], list)

    def test_all_items_have_id(self):
        """Test that all items have id field"""
        response = client.get("/menu")
        assert response.status_code == 200
        data = response.json()
        for item in data["items"]:
            assert "id" in item
            assert isinstance(item["id"], int)

    def test_all_items_have_required_fields(self):
        """Test that all items have required fields"""
        response = client.get("/menu")
        assert response.status_code == 200
        data = response.json()
        required_fields = {"id", "name", "category", "price", "description", "available"}
        for item in data["items"]:
            assert required_fields.issubset(set(item.keys()))
