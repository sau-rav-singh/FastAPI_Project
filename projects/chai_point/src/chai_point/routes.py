from fastapi import APIRouter, HTTPException, Query
from starlette import status

from .data import menu_items, menu_items_by_category, menu_items_by_id
from .models import MenuItem, MenuResponse

router = APIRouter()


@router.get("/")
def root():
    return {"message": "Welcome to Chai Point"}


@router.get("/menu", response_model=MenuResponse, status_code=status.HTTP_200_OK, tags=['menu'])
def get_menu(category: str | None = Query(None, description="Filter by chai, filter_coffee, black_chai,green_tea_herbal,shakes_coolers or combos")):
    if category:
        filtered = menu_items_by_category.get(category.lower(), [])
        if not filtered:
            raise HTTPException(status_code=404, detail=f"No item found in category: {category}")
        return MenuResponse(count=len(filtered), items=filtered)

    return MenuResponse(count=len(menu_items), items=menu_items)


@router.get("/menu/{item_id}", response_model=MenuItem, status_code=status.HTTP_200_OK, tags=['menu'])
def get_item(item_id: int):
    item = menu_items_by_id.get(item_id)
    if item is not None:
        return item
    raise HTTPException(status_code=404, detail=f"Menu item with id {item_id} not found")
