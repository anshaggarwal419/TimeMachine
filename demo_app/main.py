
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Demo Shopping Backend")


class Order(BaseModel):
    product_id: int
    quantity: int


class Payment(BaseModel):
    order_id: int
    amount: float


@app.get("/")
def home():
    return {"message": "Shopping API is running"}


@app.get("/products")
def get_products():
    return [
        {"id": 1, "name": "Laptop", "price": 50000},
        {"id": 2, "name": "Mobile", "price": 15000},
        {"id": 3, "name": "Headphones", "price": 2000}
    ]


@app.post("/orders", status_code=201)
def create_order(order: Order):
    return {
        "order_id": 101,
        "product_id": order.product_id,
        "quantity": order.quantity,
        "status": "Order placed successfully"
    }


@app.post("/payment")
def make_payment(payment: Payment):
    return {
        "order_id": payment.order_id,
        "amount": payment.amount,
        "status": "Payment successful"
    }
