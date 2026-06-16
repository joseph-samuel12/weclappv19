# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class ResLang(models.Model):
    _name = 'res.lang'
    _inherit = ['res.lang', 'weclapp.odoo.mixin']

    def process_create_operation(self, create_values):
        """Create a new Language in Odoo.

        Before creating lang, check because some languages have already been
        creating in Odoo.
        If the langs are already created (lang: iso_code to identify them), we
        just set the `external_id` field.

        Args:
            create_values (list): List of dicts to create the lang.
        """
        for value in create_values:
            name = value.get('name')
            found_lang = self.with_context(active_test=False).search(
                [('iso_code', '=', name)]
            )
            if found_lang:
                found_lang.external_id = value.get('external_id')
            else:
                self.create(value)
