# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
"""Setting a transfer that already has an invoice back to "To Be Invoiced"."""

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestPickingReinvoice(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Reinvoice Customer"})
        cls.product = cls.env["product.product"].create(
            {"name": "Reinvoice Box", "type": "product"}
        )
        picking_type = cls.env["stock.picking.type"].search(
            [
                ("code", "=", "outgoing"),
                ("warehouse_id.company_id", "=", cls.env.company.id),
            ],
            limit=1,
        )
        locations = {
            "location_id": picking_type.default_location_src_id.id,
            "location_dest_id": cls.env.ref("stock.stock_location_customers").id,
        }
        cls.picking = cls.env["stock.picking"].create(
            {
                "partner_id": cls.partner.id,
                "picking_type_id": picking_type.id,
                "move_ids": [
                    Command.create(
                        {
                            "name": cls.product.name,
                            "product_id": cls.product.id,
                            "product_uom_qty": 1,
                            "product_uom": cls.product.uom_id.id,
                            **locations,
                        }
                    )
                ],
                **locations,
            }
        )
        cls.invoice = cls.env["account.move"].create(
            {"move_type": "out_invoice", "partner_id": cls.partner.id}
        )

    def _link_invoice(self):
        self.picking.invoice_ids = self.invoice
        self.picking.set_as_invoiced()

    def _assert_invoice_state(self, state):
        self.assertEqual(self.picking.invoice_state, state)
        self.assertEqual(self.picking.move_ids.invoice_state, state)

    def test_without_invoice_it_does_not_ask(self):
        self.picking.set_as_not_billable()
        self.assertFalse(self.picking.action_set_to_be_invoiced())
        self._assert_invoice_state("2binvoiced")

    def test_a_cancelled_invoice_does_not_ask(self):
        self._link_invoice()
        self.invoice.state = "cancel"
        self.assertFalse(self.picking.action_set_to_be_invoiced())
        self._assert_invoice_state("2binvoiced")

    def test_an_existing_invoice_asks_first(self):
        self._link_invoice()
        action = self.picking.action_set_to_be_invoiced()
        self._assert_invoice_state("invoiced")

        wizard_model = self.env[action["res_model"]].with_context(**action["context"])
        wizard_form = Form(wizard_model)
        self.assertEqual(
            wizard_form.invoice_names, self.invoice._get_move_display_name()
        )
        wizard_form.save().action_confirm()
        self._assert_invoice_state("2binvoiced")

    def test_a_warehouse_user_is_asked_too(self):
        self._link_invoice()
        user = new_test_user(
            self.env,
            login="reinvoice_warehouse_user",
            password="Reinvoice-Test-2026!",
            groups="stock.group_stock_user",
        )
        picking = self.picking.with_user(user)
        with self.assertRaises(AccessError):
            picking.invoice_ids.read(["state"])
        action = picking.action_set_to_be_invoiced()
        self.assertEqual(action["res_model"], "stock.picking.reinvoice")
        wizard_model = self.env[action["res_model"]].with_user(user)
        Form(wizard_model.with_context(**action["context"])).save().action_confirm()
        self._assert_invoice_state("2binvoiced")

    def test_a_user_without_transfer_access_is_refused(self):
        self._link_invoice()
        user = new_test_user(
            self.env,
            login="reinvoice_plain_user",
            password="Reinvoice-Test-2026!",
            groups="base.group_user",
        )
        with self.assertRaises(AccessError):
            self.picking.with_user(user).action_set_to_be_invoiced()
