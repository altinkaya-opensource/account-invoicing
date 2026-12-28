# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import fields, models


class StockPickingReinvoice(models.TransientModel):
    _name = "stock.picking.reinvoice"
    _description = "Confirm Invoicing a Transfer Again"

    picking_id = fields.Many2one(
        comodel_name="stock.picking", required=True, ondelete="cascade"
    )
    invoice_names = fields.Char(string="Existing Invoices", readonly=True)

    def action_confirm(self):
        self.ensure_one()
        self.picking_id.set_to_be_invoiced()
        return {"type": "ir.actions.act_window_close"}
