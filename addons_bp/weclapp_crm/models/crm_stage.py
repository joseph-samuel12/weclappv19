# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class CrmStage(models.Model):
    _name = 'crm.stage'
    _inherit = ['crm.stage', 'weclapp.odoo.mixin']

    is_lost = fields.Boolean("Is Lost")
