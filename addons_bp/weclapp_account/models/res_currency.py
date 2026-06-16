# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class ResCurrency(models.Model):
    _name = 'res.currency'
    _inherit = ['res.currency', 'weclapp.odoo.mixin']

    def process_create_operation(self, create_values):
        """Currencies are already defined in Odoo, we just set the `external_id` field.

        Args:
            create_values (list): List of dicts to create the user.
        """
        for value in create_values:
            name = value.get('name')
            found_currency = self.with_context(active_test=False).search(
                [('name', '=', name)]
            )
            if found_currency:
                found_currency.external_id = value.get('external_id')
            else:
                self.create(value)
