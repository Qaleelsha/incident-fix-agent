import json


def lambda_handler(event, context):
    order = event["order"]

    # Assumes every order has a customer with an email
    customer_email = order["customer"]["email"]

    total = sum(item["price"] * item["qty"] for item in order["items"])
    print(f"Processing order {order['id']} for {customer_email}, total {total}")

    return {"statusCode": 200, "body": json.dumps({"total": total})}
