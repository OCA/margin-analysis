from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_update_SO_line_purchase_price(self):
        records = self.filtered(lambda x: x.state in ("draft", "sent"))
        updated_SOs = self.env["sale.order"]
        for order in records:
            if order_lines := order.order_line.filtered(
                lambda x: x.purchase_price != x.product_id.standard_price
            ):
                order_lines._compute_purchase_price()
                updated_SOs += order
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": self.env._("Update SO Line Purchase Price"),
                "message": self.env._("Updated SOs: %s")
                % ",".join(updated_SOs.mapped("name"))
                if updated_SOs
                else self.env._("None of the SOs are updated"),
                "type": "success" if updated_SOs else "warning",
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }
