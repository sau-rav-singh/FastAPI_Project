from fastapi import APIRouter

from .data import pincode_db
from .exceptions import InvalidPinCodeError, PinCodeNotFoundError
from .models import BulkRequest, BulkResponse, LocationResponse

router = APIRouter()


@router.get("/health")
def health():
    return {"service": "pincode-lookup", "status": "healthy"}


@router.get("/")
def root():
    return {"message": "Pincode lookup api"}


@router.get("/pincode/{code}", response_model=LocationResponse)
def lookup_pincode(code: str):
    if len(code) != 6 or not code.isdigit():
        raise InvalidPinCodeError(code, "Must be exactly 6 digit")

    location = pincode_db.get(code)
    if location is None:
        raise PinCodeNotFoundError(code)
    return location


@router.post("/pincode/bulk", response_model=BulkResponse)
def bulk_lookup(request: BulkRequest):
    results = []
    missing = []

    for code in request.pincodes:
        location = pincode_db.get(code)
        if location is not None:
            results.append(location)
        else:
            missing.append(code)

    return BulkResponse(
        found=len(results),
        not_found=len(missing),
        results=results,
        missing=missing,
    )
