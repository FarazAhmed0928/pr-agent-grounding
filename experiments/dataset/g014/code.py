from typing import Iterable, Mapping


def calculate_cart_total(
    items: Iterable[Mapping[str, float | int]],
    discount_percent: float = 0.0,
    tax_percent: float = 0.0,
) -> float:
    """
    Calculate the final total of a shopping cart after discount and tax.

    Args:
        items: An iterable of item dictionaries, each containing 'price'
               and optionally 'quantity' (defaults to 1).
        discount_percent: Percentage discount to apply (0 to 100).
        tax_percent: Percentage tax rate to apply (>= 0).

    Returns:
        The final total rounded to 2 decimal places.

    Raises:
        ValueError: If prices, quantities, discount, or tax values are invalid.
    """
    if not (0 <= discount_percent <= 100):
        raise ValueError("Discount percentage must be between 0 and 100.")
    if tax_percent < 0:
        raise ValueError("Tax percentage cannot be negative.")

    subtotal = 0.0
    for item in items:
        price = item["price"]
        quantity = item.get("quantity", 1)

        if price < 0 or quantity < 0:
            raise ValueError("Item price and quantity must be non-negative.")

        subtotal += price * quantity

    # Apply discount before tax
    discounted_subtotal = subtotal * (1 - discount_percent / 100)
    total_with_tax = discounted_subtotal * (1 + tax_percent / 100)

    return round(total_with_tax, 2)


# Example usage
if __name__ == "__main__":
    cart = [
        {"name": "Keyboard", "price": 75.00, "quantity": 1},
        {"name": "Mouse", "price": 25.50, "quantity": 2},
    ]

    # Subtotal: 75.00 + (25.50 * 2) = 126.00
    # 10% discount: 126.00 * 0.90 = 113.40
    # 8.25% tax: 113.40 * 1.0825 = 122.7555 -> 122.76
    total = calculate_cart_total(cart, discount_percent=10, tax_percent=8.25)
    print(f"Total: ${total:.2f}")  # Output: Total: $122.76
