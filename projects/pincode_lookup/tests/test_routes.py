import pytest
from pincode_lookup.exceptions import InvalidPinCodeError, PinCodeNotFoundError
from pincode_lookup.models import BulkRequest
from pincode_lookup.routes import bulk_lookup, lookup_pincode


def test_lookup_returns_location():
    assert lookup_pincode("110001") == {
        "pincode": "110001",
        "city": "New Delhi",
        "state": "Delhi",
        "district": "Central Delhi",
    }


def test_lookup_rejects_invalid_and_unknown_codes():
    with pytest.raises(InvalidPinCodeError):
        lookup_pincode("123")

    with pytest.raises(PinCodeNotFoundError):
        lookup_pincode("123456")


def test_bulk_lookup_preserves_found_and_missing_order_with_duplicates():
    result = bulk_lookup(BulkRequest(pincodes=["110001", "123456", "110001"]))

    assert result.found == 2
    assert result.not_found == 1
    assert [location.pincode for location in result.results] == ["110001", "110001"]
    assert result.missing == ["123456"]
