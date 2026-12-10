import unittest
from unittest.mock import MagicMock
from order_service import (
    Order,
    InventoryService,
    PaymentGateway,
    InventoryShortageError,
    PaymentFailedError,
    InvalidOrderError
)

class TestOrderService(unittest.TestCase):

    def setUp(self):
        # Create mock instances of our dependencies
        self.mock_inventory = MagicMock(spec=InventoryService)
        self.mock_payment = MagicMock(spec=PaymentGateway)
        
        # Instantiate a standard (non-VIP) order for testing
        self.order = Order(
            inventory_service=self.mock_inventory,
            payment_gateway=self.mock_payment,
            customer_email="test@example.com",
            is_vip=False
        )

    # --- 1. Initialization Tests ---
    def test_initialization(self):
        self.assertEqual(self.order.customer_email, "test@example.com")
        self.assertFalse(self.order.is_vip)
        self.assertEqual(self.order.items, {})
        self.assertFalse(self.order.is_paid)
        self.assertEqual(self.order.status, "DRAFT")

    # --- 2. Cart Management Tests ---
    def test_add_new_item(self):
        self.order.add_item("prod_1", price=10.0, quantity=2)
        self.assertIn("prod_1", self.order.items)
        self.assertEqual(self.order.items["prod_1"], {"price": 10.0, "qty": 2})

    def test_add_existing_item(self):
        self.order.add_item("prod_1", price=10.0, quantity=2)
        self.order.add_item("prod_1", price=10.0, quantity=3)
        self.assertEqual(self.order.items["prod_1"]["qty"], 5)

    def test_add_item_negative_price(self):
        with self.assertRaises(ValueError) as context:
            self.order.add_item("prod_1", price=-5.0, quantity=1)
        self.assertEqual(str(context.exception), "Price cannot be negative")

    def test_add_item_invalid_quantity(self):
        with self.assertRaises(ValueError) as context:
            self.order.add_item("prod_1", price=10.0, quantity=0)
        self.assertEqual(str(context.exception), "Quantity must be greater than zero")

        with self.assertRaises(ValueError) as context:
            self.order.add_item("prod_1", price=10.0, quantity=-2)
        self.assertEqual(str(context.exception), "Quantity must be greater than zero")

    def test_remove_item(self):
        self.order.add_item("prod_1", price=10.0, quantity=2)
        self.order.remove_item("prod_1")
        self.assertNotIn("prod_1", self.order.items)

    def test_remove_non_existent_item(self):
        # Should complete gracefully without raising an exception
        self.order.remove_item("non_existent")

    # --- 3. Pricing and Discount Tests ---
    def test_total_price(self):
        self.order.add_item("prod_1", price=10.0, quantity=2) # $20.0
        self.order.add_item("prod_2", price=15.5, quantity=1) # $15.5
        self.assertEqual(self.order.total_price, 35.5)

    def test_apply_discount_vip(self):
        vip_order = Order(
            inventory_service=self.mock_inventory,
            payment_gateway=self.mock_payment,
            customer_email="vip@example.com",
            is_vip=True
        )
        vip_order.add_item("prod_1", price=100.0, quantity=1) # Total = $100
        # VIPs get flat 20% off -> $80.0
        self.assertEqual(vip_order.apply_discount(), 80.0)

    def test_apply_discount_regular_above_100(self):
        self.order.add_item("prod_1", price=120.0, quantity=1) # Total = $120
        # Regulars get 10% off for > 100 -> $108.0
        self.assertEqual(self.order.apply_discount(), 108.0)

    def test_apply_discount_regular_exactly_100(self):
        self.order.add_item("prod_1", price=100.0, quantity=1) # Total = $100
        # Regulars only get discount if total > 100 -> $100.0 (No discount)
        self.assertEqual(self.order.apply_discount(), 100.0)

    def test_apply_discount_regular_below_100(self):
        self.order.add_item("prod_1", price=50.0, quantity=1) # Total = $50
        # No discount -> $50.0
        self.assertEqual(self.order.apply_discount(), 50.0)

    # --- 4. Checkout Flow Tests (using mock assertions) ---
    def test_checkout_success(self):
        # Setup cart
        self.order.add_item("prod_1", price=50.0, quantity=2) # Final = $100.0 (Regular, no discount)
        
        # Setup mocks
        self.mock_inventory.get_stock.return_value = 5
        self.mock_payment.charge.return_value = True

        # Perform checkout
        result = self.order.checkout()

        # Assertions
        self.assertEqual(result, {"status": "success", "charged_amount": 100.0})
        self.assertTrue(self.order.is_paid)
        self.assertEqual(self.order.status, "COMPLETED")

        # Verify mocks were called correctly
        self.mock_inventory.get_stock.assert_called_once_with("prod_1")
        self.mock_payment.charge.assert_called_once_with(100.0, "USD")
        self.mock_inventory.decrement_stock.assert_called_once_with("prod_1", 2)

    def test_checkout_empty_cart(self):
        # Checkout on empty cart should raise InvalidOrderError
        with self.assertRaises(InvalidOrderError) as context:
            self.order.checkout()
        self.assertEqual(str(context.exception), "Cannot checkout an empty cart")
        
        # Verify no external interactions occurred
        self.mock_inventory.get_stock.assert_not_called()
        self.mock_payment.charge.assert_not_called()

    def test_checkout_inventory_shortage(self):
        self.order.add_item("prod_1", price=50.0, quantity=2)
        
        # Mock stock shortage
        self.mock_inventory.get_stock.return_value = 1

        with self.assertRaises(InventoryShortageError) as context:
            self.order.checkout()
        self.assertEqual(str(context.exception), "Not enough stock for prod_1")

        # Verify no payments were charged and no stock was decremented
        self.mock_payment.charge.assert_not_called()
        self.mock_inventory.decrement_stock.assert_not_called()

    def test_checkout_payment_declined(self):
        self.order.add_item("prod_1", price=50.0, quantity=2)
        
        # Mock payment gateway rejection
        self.mock_inventory.get_stock.return_value = 5
        self.mock_payment.charge.return_value = False

        with self.assertRaises(PaymentFailedError) as context:
            self.order.checkout()
        self.assertEqual(str(context.exception), "Transaction declined by gateway")

        # Verify stock was checked, gateway was charged, but stock was NOT decremented
        self.mock_inventory.get_stock.assert_called_once_with("prod_1")
        self.mock_payment.charge.assert_called_once_with(100.0, "USD")
        self.mock_inventory.decrement_stock.assert_not_called()
        self.assertFalse(self.order.is_paid)
        self.assertEqual(self.order.status, "DRAFT")

    def test_checkout_payment_gateway_exception(self):
        self.order.add_item("prod_1", price=50.0, quantity=2)
        
        # Mock payment gateway throwing connection error
        self.mock_inventory.get_stock.return_value = 5
        self.mock_payment.charge.side_effect = Exception("Connection timed out")

        with self.assertRaises(PaymentFailedError) as context:
            self.order.checkout()
        self.assertIn("Payment gateway error: Connection timed out", str(context.exception))

        # Verify stock was checked, but stock was NOT decremented
        self.mock_inventory.decrement_stock.assert_not_called()
        self.assertFalse(self.order.is_paid)
        self.assertEqual(self.order.status, "DRAFT")

if __name__ == "__main__":
    unittest.main()
