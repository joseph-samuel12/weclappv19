# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', 'weclapp.odoo.mixin']

    sale_order_external_id = fields.Char(
        readonly=True,
        help='External Invoice Id.',
    )
    external_state = fields.Char(
        readonly=True,
        help='External Invoice Status.',
    )
    # TODO: split this logic into two addons account_service_period
    # (in this addon we define the fields in account.move)
    # and weclapp_account_service_period (that depends on the
    # previous one) where we add the mapping lines
    service_period_from = fields.Datetime()
    service_period_to = fields.Datetime()

    def _sequence_matches_date(self):
        """Override the function only incase of migration."""
        if self.env.context.get('migration'):
            return True
        return super()._sequence_matches_date()

    def post_create_process(self):
        self.change_invoice_status()

    def change_invoice_status(self):
        """We can not create invoice in any other state other than draft.

        Following code allows to change state after creation of invoice.
        """
        invoices = self.search(
            [
                ('move_type', 'in', ['out_invoice', 'in_invoice']),
                ('state', '=', 'draft'),
                ('external_id', '!=', False),
            ]
        )
        for rec in invoices:
            if rec.external_state:
                rec.state = rec.external_state
        # emulate the 'Register Payment' button for invoices with weclapp
        # state 'ENTRY_COMPLETED'
