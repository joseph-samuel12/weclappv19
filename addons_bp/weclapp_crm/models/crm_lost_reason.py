# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class CrmLostReason(models.Model):
    _name = 'crm.lost.reason'
    _inherit = ['crm.lost.reason', 'weclapp.odoo.mixin']
