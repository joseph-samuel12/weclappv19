# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class UoM(models.Model):
    _name = 'uom.uom'
    _inherit = ['uom.uom', 'weclapp.odoo.mixin']

    external_abbreviation = fields.Char("External Abbreviation")

    def process_create_operation(self, create_values):
        """Update units of measure
        We do not create units of measures coming from Weclapp,
        we only update the external_id
        Args:
            create_values (list): List of dicts to create the uom.
        """
        for value in create_values:
            name = value.get('name')
            found_uom = self.with_context(active_test=False).search(
                [('external_abbreviation', '=', name)]
            )
            if found_uom:
                found_uom.external_id = value.get('external_id')
