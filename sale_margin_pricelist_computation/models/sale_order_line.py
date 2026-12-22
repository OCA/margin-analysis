from odoo import api, models
from odoo.tools.float_utils import float_compare
from odoo.tools.safe_eval import safe_eval


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    @api.depends("pricelist_item_id", "price_unit")
    def _compute_purchase_price(self):
        self_formula = self.browse()
        for line in self:
            line = line.with_company(line.company_id)
            if not line.product_id:
                line.purchase_price = 0.0
                continue
            pricelist_item = line._get_pricelist_item_with_formula(
                "margin_cost_price_formula"
            )
            if not pricelist_item.margin_cost_price_formula:
                continue
            self_formula |= line
            eval_context = line._get_margin_pricelist_eval_context()
            safe_eval(
                str(pricelist_item.margin_cost_price_formula).strip(),
                eval_context,
                mode="exec",
                nocopy=True,
            )
            line.purchase_price = line._convert_to_sol_currency(
                eval_context.get("result", 0), line.product_id.cost_currency_id
            )
        self -= self_formula
        return super()._compute_purchase_price()

    @api.depends("pricelist_item_id")
    def _compute_margin(self):
        self_formula = self.browse()
        for line in self:
            eval_context = line._get_margin_pricelist_eval_context()
            pricelist_item = line._get_pricelist_item_with_formula(
                "margin_sale_price_formula"
            )
            if not pricelist_item.margin_sale_price_formula:
                continue
            self_formula |= line
            safe_eval(
                str(pricelist_item.margin_sale_price_formula).strip(),
                eval_context,
                mode="exec",
                nocopy=True,
            )
            quantity = (
                line.qty_delivered
                if line.qty_delivered and not line.product_uom_qty
                else line.product_uom_qty
            )
            calculated_subtotal = eval_context.get("result", 0) * quantity
            line.margin = calculated_subtotal - (line.purchase_price * quantity)
            line.margin_percent = (
                calculated_subtotal and line.margin / calculated_subtotal
            )
        self -= self_formula
        return super()._compute_margin()

    def _get_margin_pricelist_eval_context(self):
        return {
            "env": self.env,
            "context": self.env.context,
            "user": self.env.user,
            "line": self,
            "pricelist": self.pricelist_item_id.pricelist_id,
            "pricelist_item": self.pricelist_item_id,
            "product": self.product_id,
            "float_compare": float_compare,
        }

    def _get_pricelist_item_with_formula(self, field_name):
        """Helper method to retrieve the applicable pricelist item with the
        specified formula, recursively checking base pricelists if needed.
        """
        self.ensure_one()
        item = self.pricelist_item_id
        while item and not item[field_name] and item.base == "pricelist":
            rule_id = item.base_pricelist_id._get_product_rule(
                self.product_id,
                quantity=self.product_uom_qty or 1.0,
                uom=self.product_uom,
                date=self._get_order_date(),
            )
            item = self.env["product.pricelist.item"].browse(rule_id)
        return item
