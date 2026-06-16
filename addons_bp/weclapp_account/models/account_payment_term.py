# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class AccountPaymentTerm(models.Model):
    _name = "account.payment.term"
    _inherit = ['account.payment.term', 'weclapp.odoo.mixin']

    def process_create_operation(self, create_values):
        """Create a new payment term, process lines to be Odoo-suitable
        Args:
            create_values (list): List of dicts to create the payment terms.
        """
        for val_dict in create_values:
            line_ids = val_dict.get('line_ids')
            if not isinstance(line_ids, list):
                val_dict['line_ids'] = [
                    [0, 0, {"value": "percent", "value_amount": 100, "nb_days": 0}]
                ]
            self.create(val_dict)


class AccountPaymentTermLine(models.Model):
    _name = "account.payment.term.line"
    _inherit = ['account.payment.term.line', 'weclapp.odoo.mixin']
