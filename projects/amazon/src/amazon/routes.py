import asyncio
from math import ceil
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from fastapi_service_core.passwords import hash_password, verify_password
from pymongo.errors import DuplicateKeyError, PyMongoError

from . import auth, payments, store
from .auth import UserContext, get_current_user, require_admin
from .database import database, initialize_database
from .models import (
    CartItemRequest,
    CartResponse,
    CheckoutRequest,
    CheckoutResponse,
    LoginRequest,
    OrderPage,
    OrderResponse,
    OrderStatus,
    OrderStatusUpdate,
    PaymentMethod,
    PaymentStatus,
    ProductCreate,
    ProductPage,
    ProductResponse,
    ProductUpdate,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter()
STATIC_DIR = Path(__file__).resolve().parent / "static"


def mongo_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="MongoDB unavailable. Check MONGO_URI and database connectivity.",
    )


def _token_response(username: str, role: str) -> TokenResponse:
    token, expires_in = auth.issue_token(username, role)
    return TokenResponse(access_token=token, expires_in=expires_in, role=role)


@router.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")


@router.get("/health")
async def health():
    try:
        await initialize_database()
        await database.command("ping")
    except PyMongoError as error:
        raise mongo_unavailable() from error
    return {"service": "amazon", "status": "healthy"}


@router.post("/auth/register", response_model=TokenResponse, status_code=201, tags=["auth"])
async def register(request: RegisterRequest):
    auth.validate_auth_configuration()
    try:
        password_salt, password_digest = await asyncio.to_thread(
            hash_password, request.password
        )
        await store.create_user(
            request.email, password_salt, password_digest, "customer"
        )
    except DuplicateKeyError as error:
        raise HTTPException(status_code=409, detail="An account with this email already exists") from error
    except PyMongoError as error:
        raise mongo_unavailable() from error
    return _token_response(request.email, "customer")


@router.post("/auth/login", response_model=TokenResponse, tags=["auth"])
async def login(request: LoginRequest):
    auth.validate_auth_configuration()
    username = request.email.strip().casefold()
    try:
        user = await store.get_user(username)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if user is None or not await asyncio.to_thread(
        verify_password,
        request.password,
        user["password_salt"],
        user["password_hash"],
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _token_response(username, user["role"])


@router.get("/auth/me", response_model=UserResponse, tags=["auth"])
async def current_account(user: Annotated[UserContext, Depends(get_current_user)]):
    return UserResponse(email=user.username, role=user.role)


@router.get("/products", response_model=ProductPage, tags=["products"])
async def list_products(
    search: Annotated[str | None, Query(max_length=100)] = None,
    category: Annotated[str | None, Query(max_length=80)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 12,
):
    try:
        items, total = await store.list_products(
            search=search, category=category, page=page, page_size=page_size
        )
    except PyMongoError as error:
        raise mongo_unavailable() from error
    return ProductPage(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=ceil(total / page_size),
    )


@router.get("/categories", response_model=list[str], tags=["products"])
async def list_categories():
    try:
        return await store.list_categories()
    except PyMongoError as error:
        raise mongo_unavailable() from error


@router.get("/admin/products", response_model=ProductPage, tags=["admin"])
async def admin_list_products(
    _: Annotated[UserContext, Depends(require_admin)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 100,
):
    try:
        items, total = await store.list_products(
            search=None,
            category=None,
            page=page,
            page_size=page_size,
            active_only=False,
        )
    except PyMongoError as error:
        raise mongo_unavailable() from error
    return ProductPage(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=ceil(total / page_size),
    )


@router.get("/products/{product_id}", response_model=ProductResponse, tags=["products"])
async def read_product(product_id: str):
    try:
        product = await store.get_product(product_id)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.post("/products", response_model=ProductResponse, status_code=201, tags=["admin"])
async def create_product(
    request: ProductCreate,
    _: Annotated[UserContext, Depends(require_admin)],
):
    try:
        return await store.create_product(request)
    except PyMongoError as error:
        raise mongo_unavailable() from error


@router.put("/products/{product_id}", response_model=ProductResponse, tags=["admin"])
async def update_product(
    product_id: str,
    request: ProductUpdate,
    _: Annotated[UserContext, Depends(require_admin)],
):
    changes = request.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")
    try:
        product = await store.update_product(product_id, changes)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.delete(
    "/products/{product_id}",
    status_code=204,
    tags=["admin"],
)
async def delete_product(
    product_id: str,
    _: Annotated[UserContext, Depends(require_admin)],
):
    try:
        deleted = await store.delete_product(product_id)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if not deleted:
        raise HTTPException(status_code=404, detail="Product not found")


@router.get("/cart", response_model=CartResponse, tags=["cart"])
async def get_cart(user: Annotated[UserContext, Depends(get_current_user)]):
    try:
        return await store.read_cart(user.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error


@router.put("/cart/items", response_model=CartResponse, tags=["cart"])
async def put_cart_item(
    request: CartItemRequest,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    try:
        cart = await store.update_cart_item(
            user.username, request.product_id, request.quantity
        )
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if cart is None:
        raise HTTPException(
            status_code=409, detail="Product is unavailable or stock is insufficient"
        )
    return cart


@router.delete("/cart/items/{product_id}", response_model=CartResponse, tags=["cart"])
async def delete_cart_item(
    product_id: str,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    try:
        await store.remove_cart_item(user.username, product_id)
        return await store.read_cart(user.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error


@router.get("/checkout/options", tags=["orders"])
async def checkout_options():
    methods = [PaymentMethod.COD.value]
    if payments.STRIPE_ENABLED:
        methods.append(PaymentMethod.STRIPE.value)
    return {"methods": methods}


@router.post("/checkout", response_model=CheckoutResponse, tags=["orders"])
async def checkout(
    request: CheckoutRequest,
    user: Annotated[UserContext, Depends(get_current_user)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    payment_method: PaymentMethod = PaymentMethod.COD,
):
    if not idempotency_key or not 8 <= len(idempotency_key) <= 128:
        raise HTTPException(
            status_code=400,
            detail="Provide an Idempotency-Key header between 8 and 128 characters",
        )
    if payment_method == PaymentMethod.STRIPE and not payments.STRIPE_ENABLED:
        raise HTTPException(status_code=400, detail="Stripe checkout is disabled")
    if payment_method == PaymentMethod.COD and request.shipping_address is None:
        raise HTTPException(status_code=422, detail="Cash on delivery requires a shipping address")
    shipping_address = (
        request.shipping_address.model_dump()
        if request.shipping_address is not None
        else None
    )
    try:
        order, _ = await store.create_order(
            user.username, idempotency_key, payment_method, shipping_address
        )
        if order is None:
            raise HTTPException(status_code=400, detail="Your cart is empty")
        if payment_method == PaymentMethod.COD:
            return CheckoutResponse(order=order)
        existing = await store.get_order_for_checkout(user.username, idempotency_key)
        if existing and existing.get("checkout_url"):
            return CheckoutResponse(order=order, checkout_url=existing["checkout_url"])
        session = await payments.create_checkout_session(existing or order)
        updated = await store.attach_checkout_session(order["id"], session)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except payments.PaymentProviderError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if updated is None:
        raise HTTPException(status_code=500, detail="Could not save checkout session")
    return CheckoutResponse(order=updated, checkout_url=session["url"])


@router.get("/orders", response_model=OrderPage, tags=["orders"])
async def get_orders(
    user: Annotated[UserContext, Depends(get_current_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    try:
        items, total = await store.list_orders(
            user.username, page=page, page_size=page_size
        )
    except PyMongoError as error:
        raise mongo_unavailable() from error
    return OrderPage(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=ceil(total / page_size),
    )


@router.get("/admin/orders", response_model=OrderPage, tags=["admin"])
async def get_all_orders(
    _: Annotated[UserContext, Depends(require_admin)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    try:
        items, total = await store.list_orders(
            None, page=page, page_size=page_size
        )
    except PyMongoError as error:
        raise mongo_unavailable() from error
    return OrderPage(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=ceil(total / page_size),
    )


@router.patch("/admin/orders/{order_id}", response_model=OrderResponse, tags=["admin"])
async def change_order_status(
    order_id: str,
    request: OrderStatusUpdate,
    _: Annotated[UserContext, Depends(require_admin)],
):
    if request.status not in {OrderStatus.SHIPPED, OrderStatus.DELIVERED}:
        raise HTTPException(
            status_code=422,
            detail="Admins can set an order to shipped or delivered",
        )
    try:
        current = await store.get_order(order_id)
        if current is None:
            raise HTTPException(status_code=404, detail="Order not found")
        if (
            current["payment_status"] != PaymentStatus.PAID
            and current["payment_method"] != PaymentMethod.COD
        ):
            raise HTTPException(status_code=409, detail="Order has not been paid")
        if (
            request.status == OrderStatus.SHIPPED
            and current["status"] != OrderStatus.PROCESSING
        ) or (
            request.status == OrderStatus.DELIVERED
            and current["status"] != OrderStatus.SHIPPED
        ):
            raise HTTPException(status_code=409, detail="Invalid order status transition")
        updated = await store.update_order_status(order_id, request.status.value)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if updated is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return updated


@router.post("/payments/stripe/webhook", include_in_schema=False)
async def stripe_webhook(request: Request):
    try:
        event = payments.verify_webhook_signature(
            await request.body(), request.headers.get("Stripe-Signature")
        )
        await store.process_payment_event(event)
    except payments.PaymentProviderError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except TypeError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except PyMongoError as error:
        raise mongo_unavailable() from error
    return {"received": True}
