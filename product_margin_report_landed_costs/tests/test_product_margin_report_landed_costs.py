# Copyright 2025 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo import Command
from odoo.tests import new_test_user

from odoo.addons.base.tests.common import BaseCommon
from odoo.addons.product_margin.models.product_product import ProductProduct


class TestProductMarginAccumulatedLandedCost(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.category_avg = cls.env["product.category"].create(
            {
                "name": "Cat Test",
                "property_cost_method": "average",
            }
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Produtc Test",
                "detailed_type": "product",
                "categ_id": cls.category_avg.id,
                "company_id": cls.env.company.id,
            }
        )
        cls.freight = cls.env["product.product"].create(
            {
                "name": "Freight",
                "detailed_type": "service",
                "landed_cost_ok": True,
            }
        )
        cls.landed_cost_journal = cls.env["account.journal"].create(
            {
                "name": "Landed Costs",
                "code": "TLC",
                "type": "general",
            }
        )
        warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.env.company.id)], limit=1
        )
        cls.receipt = cls.env["stock.picking"].create(
            {
                "picking_type_id": warehouse.in_type_id.id,
                "location_id": cls.env.ref("stock.stock_location_suppliers").id,
                "location_dest_id": warehouse.lot_stock_id.id,
                "move_ids": [
                    Command.create(
                        {
                            "name": cls.product.name,
                            "product_id": cls.product.id,
                            "product_uom_qty": 10.0,
                            "product_uom": cls.product.uom_id.id,
                            "price_unit": 10.0,
                            "location_id": cls.env.ref(
                                "stock.stock_location_suppliers"
                            ).id,
                            "location_dest_id": warehouse.lot_stock_id.id,
                        }
                    )
                ],
            }
        )
        cls.receipt.action_confirm()
        cls.receipt.move_ids.quantity = 10.0
        cls.receipt.button_validate()
        cls.invoicing_user = new_test_user(
            cls.env,
            login="margin_invoicing_user",
            groups="account.group_account_invoice,stock.group_stock_user",
        )

    @classmethod
    def _create_landed_cost(cls, amount, date):
        landed_cost = cls.env["stock.landed.cost"].create(
            {
                "date": date,
                "picking_ids": [Command.set(cls.receipt.ids)],
                "account_journal_id": cls.landed_cost_journal.id,
                "cost_lines": [
                    Command.create(
                        {
                            "name": cls.freight.name,
                            "product_id": cls.freight.id,
                            "price_unit": amount,
                            "split_method": "equal",
                        }
                    )
                ],
            }
        )
        landed_cost.compute_landed_cost()
        return landed_cost

    def test_accumulated_landed_costs_only_validated(self):
        self._create_landed_cost(100.0, "2022-06-15").button_validate()
        self._create_landed_cost(30.0, "2022-06-15")
        self._create_landed_cost(50.0, "2022-06-15").button_cancel()
        product = self.product.with_user(self.invoicing_user).with_context(
            date_from="2022-01-01", date_to="2022-12-31"
        )
        self.assertEqual(product.accumulated_landed_costs, 100.0)

    def test_accumulated_landed_costs_other_company(self):
        self._create_landed_cost(100.0, "2022-06-15").button_validate()
        other_company = self.env["res.company"].create({"name": "Other Company"})
        product = self.product.with_context(
            date_from="2022-01-01",
            date_to="2022-12-31",
            force_company=other_company.id,
        )
        self.assertEqual(product.accumulated_landed_costs, 0.0)

    def test_compute_product_margin_fields_values(self):
        product = self.product
        super_values = {
            "sale_num_invoiced": 10.0,
            "purchase_num_invoiced": 5.0,
            "total_cost": 50.0,
            "turnover": 200.0,
            "date_from": "2022-01-01",
            "date_to": "2022-12-31",
        }
        original = ProductProduct._compute_product_margin_fields_values

        def fake_super(records):
            # Keep every key product_margin returns, so that other overrides
            # between this module and product_margin still find them.
            res = original(records)
            res[product.id].update(super_values)
            return res

        fake_accumulated_cost = 100.0
        StockValuationAdjustmentLines = self.env["stock.valuation.adjustment.lines"]
        with patch.object(
            ProductProduct,
            "_compute_product_margin_fields_values",
            autospec=True,
            side_effect=fake_super,
        ):
            with patch.object(
                type(StockValuationAdjustmentLines),
                "_read_group",
                return_value=[(product, fake_accumulated_cost)],
            ):
                result = product._compute_product_margin_fields_values()
                self.assertEqual(
                    result[product.id]["accumulated_landed_costs"],
                    fake_accumulated_cost,
                )
                expected_avg_price = (
                    super_values["total_cost"] + fake_accumulated_cost
                ) / super_values["purchase_num_invoiced"]

                expected_margin = super_values["turnover"] - (
                    super_values["sale_num_invoiced"] * expected_avg_price
                )
                self.assertEqual(
                    result[product.id]["purchase_avg_price"],
                    expected_avg_price,
                )
                self.assertEqual(
                    result[product.id]["total_margin"],
                    expected_margin,
                )
