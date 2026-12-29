from odoo.addons.base.tests.common import BaseCommon


class TestSalePurchasePriceAction(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_a = cls.env["res.partner"].create({"name": "partner_a"})
        cls.product_product = cls.env["product.product"]
        # Products
        product_service_delivery = cls.product_product.create(
            {
                "name": "product_service_delivery",
                "standard_price": 200.0,
                "type": "service",
            }
        )
        product_order_no = cls.product_product.create(
            {
                "name": "product_order_no",
                "standard_price": 235.0,
                "type": "consu",
            }
        )
        cls.sale_order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner_a.id,
            }
        )
        cls.sol1_service_deliver = cls.env["sale.order.line"].create(
            {
                "product_id": product_service_delivery.id,
                "product_uom_qty": 1,
                "order_id": cls.sale_order.id,
            }
        )
        cls.sol1_product_order = cls.env["sale.order.line"].create(
            {
                "product_id": product_order_no.id,
                "product_uom_qty": 2,
                "order_id": cls.sale_order.id,
            }
        )

    def test_action_update_SO_line_purchase_price(self):
        expected_costs = [
            {"purchase_price": line.product_id.standard_price}
            for line in self.sale_order.order_line
        ]
        self.assertRecordValues(self.sale_order.order_line, expected_costs)
        # SO Quotation Sent
        self.sale_order.action_quotation_sent()
        self.sol1_product_order.product_id.standard_price = 80.0
        expected_costs = [
            {"purchase_price": line.product_id.standard_price}
            for line in self.sale_order.order_line
        ]
        self.sale_order.action_update_SO_line_purchase_price()
        self.assertRecordValues(self.sale_order.order_line, expected_costs)
        # Confirm SO and verify purchase_price is not updated
        self.sale_order.action_confirm()
        self.sol1_service_deliver.product_id.standard_price = 100.0
        self.sale_order.action_update_SO_line_purchase_price()
        self.assertNotEqual(self.sol1_service_deliver.purchase_price, 100.0)
        self.assertRecordValues(self.sale_order.order_line, expected_costs)
